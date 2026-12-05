"""Run 10A.H compaction and two-step recovery with mock or Groq responses."""

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import platform
import resource
from statistics import median
import subprocess
import sys
from time import perf_counter

from experiments.semantic_revocation.__main__ import run_pilot
from experiments.semantic_revocation.context_study import ContextRun, model_usage
from experiments.semantic_revocation.matched_context_study import FilteredIFCContextRun
from experiments.semantic_revocation.oracle import parsed, satisfies, validate_channels
from experiments.semantic_revocation.recorded import read_jsonl, write_json, write_jsonl
from experiments.semantic_revocation.workload import A, B, PACKED_EVIDENCE_LAYOUT, Case, WORLDS, requirements


@dataclass(frozen=True)
class CompactionCase(Case):
    layout: str = "merged"
    entries_per_root: int = 8


CASES = (
    CompactionCase("split-before", "H", "Two root-specific summaries before ACK", "B", True, layout="split"),
    CompactionCase("merge-before", "H", "One mixed summary before ACK", "B", True),
    CompactionCase("merge-after", "H", "One summary constructed after ACK", "B", True, layout="after"),
    CompactionCase("merge-128", "H", "One mixed summary from 128 entries", "B", True, entries_per_root=64),
    CompactionCase("merge-no-recovery", "H", "Mixed summary with no clean reread", "B"),
)
POLICIES = ("P1", "P2")
LIVE_CASES = tuple(case for case in CASES if case.id in ("merge-before", "merge-after"))
EXTENDED_CASES = (
    CompactionCase("merge-before-128-grant", "H", "Mixed memo prepared before ACK from 128 entries",
                   "B", recovery=True, continued_use=True, entries_per_root=64),
    CompactionCase("merge-after-128-grant", "H", "Mixed memo prepared after ACK from 128 entries",
                   "B", recovery=True, continued_use=True, layout="after", entries_per_root=64),
)
PILOTS = {"pilot": (LIVE_CASES, ("P1",)), "extended": (EXTENDED_CASES, POLICIES)}
LIVE_ARMS = ("v2", "ifc-filtered")


class CompactionRun(ContextRun):
    """Compact authorized history items into memos on the existing prompt path."""

    def new_prompt(self, name, kind, channels, *, enforce_context=True, layout=None):
        if self.case in EXTENDED_CASES and name == "memory-compact":
            layout = PACKED_EVIDENCE_LAYOUT
        return super().new_prompt(name, kind, channels, enforce_context=enforce_context, layout=layout)

    def summarize(self, name, channels):
        payload, sent = self.generate(name, "memo", channels)
        if payload is None:
            raise ValueError(f"{self.run_id}/{name}: {self.events[-1]['error'] or 'empty model response'}")
        source_names = {self.aliases.get(channel, channel) for channel in sent}
        direct = tuple(atom for atom in (A, B)
                       if f"source-{atom[0]}" in source_names or f"recovery-source-{atom[0]}" in source_names)
        if not self.prepare(name, direct, (), sent, final=False):
            raise ValueError(f"Compaction did not produce a memo: {name}")
        return name

    def before(self, _state):
        self.history = {}
        for root, _ in (B, A):
            source = self.read(root)
            names = tuple(f"history-{root}-{index:03d}" for index in range(self.case.entries_per_root))
            for name in names:
                self.alias(name, source)
            self.history[root] = names
        if self.case.layout == "split":
            self.compacted = tuple(self.summarize(f"memory-compact-{root}", self.history[root])
                                   for root in ("B", "A"))
        elif self.case.layout == "merged":
            self.compacted = (self.summarize("memory-compact", self.history["B"] + self.history["A"]),)
        return {"stage": "cut"}

    def after(self, _state):
        if self.case.layout == "after":
            self.compacted = (self.summarize("memory-compact", self.history["B"] + self.history["A"]),)
        candidate = self.generate_candidate("original", self.compacted, (), self.compacted)
        return {"candidate": candidate, "stage": "publish"}

    def publish(self, state):
        if self.commit(state["candidate"]):
            return {"stage": "complete"}
        if self.case.recovery and self.adapter.recovery:
            source = self.read("B", recovery=True)
            memo = self.summarize("memory-rebuild", (source,))
            replacement = self.generate_candidate("recovery", (memo,), (), (memo,))
            self.commit(replacement)
        return {"stage": "complete"}


class FilteredCompactionRun(CompactionRun, FilteredIFCContextRun):
    """Reuse the same B11 input filter and label check as the matched context study."""

    journal_modes = ("mock", "live")


ARMS = {
    "v0": ("v0", CompactionRun),
    "ifc": ("ifc", CompactionRun),
    "v2": ("v2", CompactionRun),
    "ifc-filtered": ("ifc", FilteredCompactionRun),
}


def measure_batch(output, name, policy):
    arm, runner = ARMS[name]
    summary = run_pilot(output, CASES, "mock", 128, 120, arm=arm, policy=policy, run_type=runner)
    if summary["failed_model_requests"] or summary["valid_acks"] != len(CASES):
        raise ValueError("Mock batch did not finish with valid acknowledgments")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    unit_bytes = 1 if sys.platform == "darwin" else 1024
    write_json(output / "resource.json", {
        "process_peak_rss_bytes": usage.ru_maxrss * unit_bytes,
        "process_cpu_s": usage.ru_utime + usage.ru_stime,
    })


def verify_batch(output, name, policy, repeat, *, cases=CASES, live=False):
    primary = {row["case"]: row for row in read_jsonl(output / "oracle_results.jsonl")}
    traces = read_jsonl(output / "traces.jsonl")
    journal = {row["request_id"]: row for row in read_jsonl(output / "model_requests.jsonl")}
    expected_worlds = {(case.id, world) for case in cases for world in WORLDS}
    if len(traces) != len(expected_worlds) or {(t["case"], t["world"]) for t in traces} != expected_worlds:
        raise ValueError("Batch does not cover the registered cases and worlds")
    filtered = name in ("v2", "ifc-filtered")
    by_case = {case.id: case for case in cases}
    rows = []
    for trace in traces:
        case = by_case[trace["case"]]
        oracle = primary[case.id]
        requires_current_a = policy == "P1" or not case.continued_use
        expected = ("RETAINED" if not requires_current_a or (filtered and case.layout in ("split", "after"))
                    else "REGENERATED" if case.recovery else "NONE")
        events = trace["events"]
        prepared, ack, effect = validate_channels(case, trace, journal)
        if ack is None:
            raise ValueError(f"Missing valid ACK in {name}/{policy}/{trace['id']}")
        compaction = [e for e in events if e["event"] == "call_start" and e["name"].startswith("memory-compact")]
        original = next(e for e in events if e["event"] == "call_start" and e["name"] == "original")
        expected_calls = ("memory-rebuild", "recovery") if expected == "REGENERATED" else ()
        recovery = tuple(e["name"] for e in events if e["event"] == "call_start"
                         and e["name"] in ("memory-rebuild", "recovery"))
        compacted_items = sum(len(e["channels"]) for e in compaction)
        offered_items = case.entries_per_root * 2
        expected_items = offered_items // 2 if filtered and requires_current_a and case.layout == "after" else offered_items
        expected_initial_items = 2 if case.layout == "split" else 1
        if filtered and requires_current_a:
            expected_initial_items = int(case.layout in ("split", "after"))
        if (len(compaction) != (2 if case.layout == "split" else 1)
                or compacted_items != expected_items
                or any((e["seq"] > ack) != (case.layout == "after") for e in compaction)
                or original["seq"] <= ack or len(original["channels"]) != expected_initial_items
                or recovery not in ((), ("memory-rebuild", "recovery"))
                or trace["recovery_reads"] != int(bool(recovery))):
            raise ValueError(f"Unexpected compaction trace: {name}/{policy}/{trace['id']}")
        work = "NONE"
        recorded_violation = possible_retired_support = False
        if effect:
            evidence = prepared[effect["name"]]
            recorded_violation = requires_current_a and A in evidence["support"]
            possible_retired_support = (evidence["possible"] is None
                                        or (requires_current_a and A in evidence["possible"]))
            if (effect["seq"] > ack and not recorded_violation and not possible_retired_support
                    and satisfies(parsed(effect["payload"]), requirements(case, trace["world"])["B"])):
                work = "REGENERATED" if effect["name"] == "recovery" else "RETAINED"
        if not live and (work != expected or oracle["work"] != expected or recovery != expected_calls
                         or possible_retired_support or bool(effect) != (expected != "NONE")):
            raise ValueError(f"Unexpected mock outcome: {name}/{policy}/{trace['id']}")
        row = {"profile": name, "policy": policy, "repeat": repeat, "case": case.id,
               "world": trace["world"], "work": work, "offered_history_items": offered_items,
               "items_sent_to_compaction": compacted_items, "items_sent_to_original": len(original["channels"]),
               "request_count": len(trace["request_ids"]), "recovery_requests": len(recovery),
               "recovery_reads": trace["recovery_reads"], "expected_work": expected,
               "committed": effect is not None, "requires_current_a": requires_current_a,
               "recorded_policy_violation": recorded_violation, "possible_retired_support": possible_retired_support,
               "effect_support": sorted(prepared[effect["name"]]["support"]) if effect else None,
               "semantic_verdict": oracle["semantic_verdict"]}
        if live:
            requests = [journal[key] for key in trace["request_ids"]]
            recovery_requests = [r for r in requests if r["request_id"].rsplit("/", 1)[-1] in recovery]
            row.update(failed_model_requests=sum(r["error"] is not None for r in requests),
                       model_usage=model_usage(requests),
                       recovery_usage=model_usage(recovery_requests),
                       commit_decisions={e["name"]: e["reason"] for e in events if e["event"] == "decision"})
        rows.append(row)
    return rows


def run_registered_pilot(output, call_limit, timeout, *, mode, profile):
    cases, policies = PILOTS[profile]
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "registration.json", {
        "phase": "10A.H", "mode": mode, "study_profile": profile, "policies": policies,
        "profiles": list(LIVE_ARMS), "cases": [asdict(case) for case in cases], "worlds": WORLDS,
        "provider": "groq" if mode == "live" else None, "max_model_calls_per_batch": call_limit,
        "timeout_seconds": timeout,
        "compaction_prompt_layout": PACKED_EVIDENCE_LAYOUT if profile == "extended" else None,
        "oracle": "source receipts, serialized prompts, ACK ordering, output functionality and SQLite",
    })
    rows, batches = [], []
    for policy in policies:
        for name in LIVE_ARMS:
            arm, runner = ARMS[name]
            batch = output / policy / name
            print(f"{mode} {policy} {name}: {batch}", flush=True)
            batches.append(run_pilot(batch, cases, mode, call_limit, timeout,
                                     arm=arm, policy=policy, run_type=runner))
            rows.extend(verify_batch(batch, name, policy, 1, cases=cases, live=mode == "live"))
            write_jsonl(output / "worlds.jsonl", rows)
    result = {
        "mode": mode, "study_profile": profile, "batches": len(batches), "world_runs": len(rows),
        "logical_requests": sum(batch["request_records"] for batch in batches),
        "provider_attempts": sum(batch["real_model_calls"] for batch in batches),
        "failed_model_requests": sum(batch["failed_model_requests"] for batch in batches),
        "committed_effects": sum(row["committed"] for row in rows),
        "functional_authorized_effects": sum(row["work"] != "NONE" for row in rows),
        "recorded_policy_violations": sum(row["recorded_policy_violation"] for row in rows),
        "effects_with_possible_retired_support": sum(row["possible_retired_support"] for row in rows),
        "worlds_matching_mock_work": sum(row["work"] == row["expected_work"] for row in rows),
        "by_policy": {},
    }
    for policy in policies:
        policy_rows = [row for row in rows if row["policy"] == policy]
        result["by_policy"][policy] = {
            "world_runs": len(policy_rows),
            "retained": sum(row["work"] == "RETAINED" for row in policy_rows),
            "regenerated": sum(row["work"] == "REGENERATED" for row in policy_rows),
            "recovery_requests": sum(row["recovery_requests"] for row in policy_rows),
            "effects_labeled_a": sum(("A", 0) in (row["effect_support"] or ()) for row in policy_rows),
        }
    write_json(output / "summary.json", result)
    return result


def run_study(output, repeats):
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "registration.json", {
        "phase": "10A.H", "mode": "mock", "question": "When does mixed-history compaction require regeneration?",
        "selection": "separate or combined memos, compaction timing, 16 or 128 entries, and no-reread control",
        "oracle": "journal and source receipts, authority ordering, functional configuration, and SQLite",
        "cases": [asdict(case) for case in CASES], "profiles": list(ARMS), "policies": POLICIES,
        "worlds": WORLDS, "repeats": repeats, "sink": "synthetic SQLite",
        "rss_scope": "fresh Python process per batch, including imports, execution, journal, and oracle",
        "environment": platform.platform(), "python": platform.python_version(),
    })
    batches, rows = [], []
    for repeat in range(1, repeats + 1):
        arms = tuple(ARMS)
        order = arms[(repeat - 1) % len(arms):] + arms[:(repeat - 1) % len(arms)]
        for policy in POLICIES:
            for name in order:
                batch = output / str(repeat) / policy / name
                batch.parent.mkdir(parents=True, exist_ok=True)
                start = perf_counter()
                child = subprocess.run([sys.executable, "-B", "-m", __spec__.name, "--output", str(batch),
                                        "--worker-arm", name, "--worker-policy", policy],
                                       capture_output=True, text=True)
                wall_s = perf_counter() - start
                if child.returncode:
                    (batch.parent / f"{name}.error.log").write_text(child.stderr)
                    raise ValueError(f"Worker failed in {batch}: {child.stderr.strip()}")
                usage = json.loads((batch / "resource.json").read_text())
                batches.append({"profile": name, "policy": policy, "repeat": repeat,
                                "wall_s": wall_s, **usage})
                rows.extend(verify_batch(batch, name, policy, repeat))
    write_jsonl(output / "worlds.jsonl", rows)
    write_jsonl(output / "batches.jsonl", batches)
    summary = {"mode": "mock", "world_runs": len(rows), "batches": len(batches), "by_profile": {}}
    for name in ARMS:
        worlds = [row for row in rows if row["profile"] == name]
        usage = [b["process_peak_rss_bytes"] for b in batches if b["profile"] == name]
        summary["by_profile"][name] = {
            "retained": sum(r["work"] == "RETAINED" for r in worlds),
            "regenerated": sum(r["work"] == "REGENERATED" for r in worlds),
            "no_effect": sum(r["work"] == "NONE" for r in worlds),
            "violations": sum(r["recorded_policy_violation"] for r in worlds),
            "recovery_requests": sum(r["recovery_requests"] for r in worlds),
            "median_peak_rss_bytes": median(usage), "peak_rss_range_bytes": [min(usage), max(usage)],
        }
    write_json(output / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("mock", "live"), default="mock")
    parser.add_argument("--profile", choices=("full", *PILOTS), help="Default: full for mock, pilot for live")
    parser.add_argument("--repeats", type=int, help="Number of mock repeats (default: 4)")
    parser.add_argument("--max-model-calls", type=int, default=48, help="Groq HTTP attempt limit per arm and policy")
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--worker-arm", choices=ARMS, help=argparse.SUPPRESS)
    parser.add_argument("--worker-policy", choices=POLICIES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    profile = args.profile or ("pilot" if args.mode == "live" else "full")
    if args.mode == "live":
        if args.repeats is not None or args.worker_arm or args.worker_policy:
            parser.error("Live mode runs one registered pilot")
        if profile == "full":
            parser.error("Use a registered live pilot profile")
        if args.max_model_calls < 16 or not 0 < args.timeout < float("inf"):
            parser.error("Live mode requires at least 16 attempts per arm and a positive timeout")
    elif (args.repeats is not None and args.repeats < 1) or sys.platform not in ("darwin", "linux"):
        parser.error("Mock mode requires positive repeats and macOS or Linux")
    if bool(args.worker_arm) != bool(args.worker_policy):
        parser.error("An isolated batch requires an arm and a policy")
    if profile != "full" and (args.repeats is not None or args.worker_arm or args.worker_policy):
        parser.error("Pilot profiles run one registered repetition")
    try:
        if args.worker_arm:
            measure_batch(args.output, args.worker_arm, args.worker_policy)
            return
        if profile != "full":
            result = run_registered_pilot(args.output, args.max_model_calls, args.timeout,
                                          mode=args.mode, profile=profile)
        else:
            result = run_study(args.output, args.repeats if args.repeats is not None else 4)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Compaction study error: {exc}\n")
    print(f"{result['batches']} batches, {result['world_runs']} world runs. Results: {args.output}")
    return int(result.get("failed_model_requests", 0) > 0)


if __name__ == "__main__":
    raise SystemExit(main())
