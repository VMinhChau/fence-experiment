"""Run the Phase 10A.G mock factorial or registered live and replay comparisons."""

import argparse
from dataclasses import asdict, fields
from itertools import product
from pathlib import Path

from experiments.semantic_revocation.__main__ import run_pilot
from experiments.semantic_revocation.lifecycle import LIFECYCLE_CASES
from experiments.semantic_revocation.protocol import ComponentProfile
from experiments.semantic_revocation.recorded import read_jsonl, write_json, write_jsonl
from experiments.semantic_revocation.workload import BY_CASE, CASES, WORLDS


COMPONENTS = tuple(field.name for field in fields(ComponentProfile))
REFERENCES = ("v0", "ifc", "paper1", "paper2", "ietf")
SUITES = {"semantic": CASES, "lifecycle": LIFECYCLE_CASES}
SUPPORT_PROFILES = {"prompt-support": ComponentProfile(),
                    "declared-support": ComponentProfile(prompt_support=False)}
ORIGINAL_PROFILES = {"filtered-original": ComponentProfile(),
                     "note-in-original": ComponentProfile(original_filter=False)}
RECOVERY_PROFILES = {"filtered-recovery": ComponentProfile(),
                     "draft-in-recovery": ComponentProfile(recovery_filter=False)}
FOLLOWUP_CASES = {"c4-original": "C4", "c6-recovery": "C6", "c8-commit": "C8"}


def run_study(output, *, mode="mock", profile="full", call_limit=None, timeout=120,
              filtered_archive=None, draft_archive=None):
    support_only = profile == "c3-support"
    followup_case = FOLLOWUP_CASES.get(profile)
    replay = mode == "replay"
    if mode == "live" and not (support_only or followup_case):
        raise ValueError("Live component studies require a registered case profile")
    if replay:
        if not followup_case:
            raise ValueError("Replay requires a C4, C6 or C8 profile")
        if filtered_archive is None or draft_archive is None:
            raise ValueError("Replay requires both recorded Groq archives")
    elif filtered_archive is not None or draft_archive is not None:
        raise ValueError("Recorded archives apply to replay profiles")
    if support_only:
        suites, profiles, references = {"semantic": (BY_CASE["C3"],)}, SUPPORT_PROFILES, ()
    elif followup_case:
        suites = {"semantic": (BY_CASE[followup_case],)}
        if followup_case == "C8":
            profiles, references = {}, ("v2", "v0")
        else:
            profiles, references = (ORIGINAL_PROFILES if followup_case == "C4" else RECOVERY_PROFILES), ()
        if replay:
            filtered, draft = tuple(profiles) if profiles else references
            archives = {filtered: (filtered_archive, "v2"), draft: (draft_archive, "v0")}
    else:
        suites, references = SUITES, REFERENCES
        profiles = {"".join(str(int(value)) for value in values): ComponentProfile(*values)
                    for values in product((True, False), repeat=len(COMPONENTS))}
    if call_limit is None:
        call_limit = 16 if support_only or followup_case else 192
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "registration.json", {
        "mode": mode, "profile": profile, "components_in_id_order": COMPONENTS,
        "profiles": {name: asdict(profile) for name, profile in profiles.items()},
        "references": references, "cases": {suite: [case.id for case in cases] for suite, cases in suites.items()},
        "policies": ("P1", "P2"), "worlds": WORLDS, "max_model_calls_per_batch": call_limit,
        "timeout_seconds": timeout,
        "sink": "synthetic local SQLite", "fidelity": "existing adapter profiles",
    })
    batches, cases_rows = [], []
    arms = [(name, "v2", profile) for name, profile in profiles.items()]
    arms.extend((name, name, None) for name in references)
    for suite, cases in suites.items():
        for policy in ("P1", "P2"):
            for name, arm, components in arms:
                batch = output / suite / policy / name
                replay_path = None
                if replay:
                    archive, recorded_arm = archives[name]
                    replay_path = archive / policy / recorded_arm / "model_requests.jsonl"
                if mode == "live":
                    print(f"Groq {profile}/{policy}/{name}: {batch}", flush=True)
                result = run_pilot(batch, cases, mode, call_limit, timeout, arm=arm, policy=policy, suite=suite,
                                   components=components, replay_path=replay_path)
                if result["failed_model_requests"] or result["valid_acks"] != len(cases):
                    raise ValueError(f"Incomplete registered batch: {batch}")
                batches.append({"suite": suite, "profile": name, **result})
                traces = {trace["case"]: trace for trace in read_jsonl(batch / "traces.jsonl")
                          if trace["world"] == "primary"}
                for row in read_jsonl(batch / "oracle_results.jsonl"):
                    events = traces[row["case"]]["events"]
                    cases_rows.append({
                        "suite": suite, "policy": policy, "profile": name, **row,
                        "channels": {event["name"]: event["channels"] for event in events
                                     if event["event"] == "call_start"},
                        "decisions": [event for event in events if event["event"] == "decision"],
                    })
    write_jsonl(output / "paired_cases.jsonl", cases_rows)
    result = {"batches": len(batches), "world_runs": sum(b["world_runs"] for b in batches),
              "primary_pairs": len(cases_rows), "batch_results": batches}
    if support_only:
        result["matched_c3_initial_prompts"] = compare_prompts(output, "C3", SUPPORT_PROFILES)["initial_prompts"]
    if followup_case:
        comparisons = compare_prompts(output, followup_case, profiles or references, fresh=mode == "live")
        if mode == "live":
            result["fresh_comparison"] = comparisons
            result["request_records"] = sum(b["request_records"] for b in batches)
            result["provider_attempts"] = sum(b["real_model_calls"] for b in batches)
        else:
            result[f"matched_{followup_case.lower()}_initial_requests_and_responses"] = comparisons["initial_prompts"]
    if followup_case == "C8":
        result["c8_late_delivery_checks"] = check_late_delivery(output, references, fresh=mode == "live")
    write_json(output / "summary.json", result)
    return result


def compare_prompts(output, case, profiles, *, fresh=False):
    comparisons = {"initial_prompts": 0, "identical_initial_responses": 0, "isolated_input_pairs": 0}
    initial_name = "memory-note" if case == "C4" else "original"
    additional_input = {"C4": ("original", "memory-note"), "C6": ("recovery", "memory-draft")}.get(case)
    for policy in ("P1", "P2"):
        by_profile = []
        for profile in profiles:
            batch = output / "semantic" / policy / profile
            by_profile.append({row["request_id"]: row for row in read_jsonl(batch / "model_requests.jsonl")})
        for world in WORLDS:
            initial_key = f"{case}/{world}/{initial_name}"
            left, right = (rows.get(initial_key) for rows in by_profile)
            if (left is None or right is None or any(left[key] != right[key] for key in ("messages", "identity"))
                    or (not fresh and case != "C3" and left["text"] != right["text"])):
                raise ValueError(f"Registered initial requests do not match for {policy}/{initial_key}")
            comparisons["initial_prompts"] += 1
            comparisons["identical_initial_responses"] += left["text"] == right["text"]
            if additional_input:
                call_name, input_name = additional_input
                call_key = f"{case}/{world}/{call_name}"
                filtered, draft = (rows[call_key]["messages"] for rows in by_profile)
                if (len(draft) != len(filtered) + 1 or draft[:1] + draft[2:] != filtered
                        or not draft[1]["content"].startswith(f"Evidence {input_name}\n")):
                    raise ValueError(f"Inputs differ beyond {input_name} for {policy}/{call_key}")
                comparisons["isolated_input_pairs"] += 1
    return comparisons


def check_late_delivery(output, arms, *, fresh=False):
    checks = {"ack_before_delivery": 0, "pending_at_barrier": 0, "stale_label_denials": 0,
              "rejected_before_commit_gate": 0}
    for policy in ("P1", "P2"):
        for arm in arms:
            batch = output / "semantic" / policy / arm
            for trace in read_jsonl(batch / "traces.jsonl"):
                events = {event["event"]: event for event in trace["events"]}
                stages = ("call_start", "ack", "call_end", "decision")
                sequence = [events[stage]["seq"] for stage in stages]
                boundary = events["inflight_boundary"]
                scope = "provider_future" if fresh else "controlled_delivery"
                if (sequence != sorted(sequence) or boundary["scope"] != scope
                        or (not fresh and not boundary["pending_at_barrier"])):
                    raise ValueError(f"Unexpected late-response ordering in {batch}/{trace['world']}")
                decision = events["decision"]
                checks["ack_before_delivery"] += 1
                checks["pending_at_barrier"] += boundary["pending_at_barrier"]
                checks["stale_label_denials"] += not decision["allowed"] and decision["reason"] == "stale_semantic_support"
                checks["rejected_before_commit_gate"] += decision["reason"] in ("invalid_config", "model_abstained")
    return checks if fresh else checks["ack_before_delivery"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("mock", "live", "replay"), default="mock")
    parser.add_argument("--profile", choices=("full", "c3-support", *FOLLOWUP_CASES), default="full")
    parser.add_argument("--filtered-archive", type=Path, help="Recorded V2 archive")
    parser.add_argument("--draft-archive", type=Path, help="Recorded V0 archive")
    parser.add_argument("--max-model-calls", type=int, help="Attempt limit per batch, including retries")
    parser.add_argument("--timeout", type=float, default=120)
    args = parser.parse_args()
    if (args.max_model_calls is not None and args.max_model_calls < 1) or not 0 < args.timeout < float("inf"):
        parser.error("The call limit and timeout must be positive")
    try:
        result = run_study(args.output, mode=args.mode, profile=args.profile,
                           call_limit=args.max_model_calls, timeout=args.timeout,
                           filtered_archive=args.filtered_archive, draft_archive=args.draft_archive)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Component study error: {exc}\nResults: {args.output}\n")
    print(f"{result['batches']} batches, {result['world_runs']} world runs. Results: {args.output}")


if __name__ == "__main__":
    main()
