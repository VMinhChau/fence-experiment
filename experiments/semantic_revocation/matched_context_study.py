"""Compare V2 with conservative IFC given the same prompt filtering in 10A.H."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from experiments.semantic_revocation.__main__ import run_pilot
from experiments.semantic_revocation.context_study import ContextRun, PROFILES
from experiments.semantic_revocation.recorded import read_jsonl, write_json, write_jsonl
from experiments.semantic_revocation.workload import WORLDS


class FilteredIFCContextRun(ContextRun):
    """B11 receives the authorized channels and labels the resulting data flow."""

    journal_modes = ("mock", "replay")

    def __init__(self, case, world, policy, arm, run_id, journal, sink, *, components=None):
        if arm != "ifc" or journal.mode not in self.journal_modes or components is not None:
            raise ValueError("Unsupported B11 context profile")
        super().__init__(case, world, policy, arm, run_id, journal, sink)

    @property
    def tracks_prompt_channels(self):
        return True

    def observe(self, artifact, effective):
        super().observe(artifact, effective)
        if self.adapter.labels[artifact.artifact_id] != effective:
            raise ValueError("B11 labels differ from the union of the serialized channels")


ARMS = {"v2": ("v2", ContextRun), "ifc-filtered": ("ifc", FilteredIFCContextRun)}


def registered_batches(replay_summary):
    if replay_summary is None:
        cases, policies, _ = PROFILES["full"]
        return cases, [(1, policy, None) for policy in policies]
    cases, policies, _ = PROFILES["pilot"]
    report = json.loads(replay_summary.read_text())
    entries = [b for b in report["batch_results"] if b["arm"] == "v2"]
    actual = {(b["repeat"], b["policy"]) for b in entries}
    expected = {(repeat, policy) for repeat in (1, 2, 3) for policy in policies}
    if (report["mode"] != "live" or report["profile"] != "pilot" or actual != expected
            or len(entries) != len(expected) or any(b["failed_model_requests"] for b in entries)):
        raise ValueError("Expected the completed three-repeat Groq context pilot")
    return cases, [(b["repeat"], b["policy"], replay_summary.parent / b["batch_path"] / "model_requests.jsonl")
                   for b in entries]


def case_results(batches, cases, repeat, policy):
    traces, journals, oracle = {}, {}, {}
    for name, path in batches.items():
        traces[name] = {(t["case"], t["world"]): t for t in read_jsonl(path / "traces.jsonl")}
        journals[name] = {r["request_id"]: r for r in read_jsonl(path / "model_requests.jsonl")}
        oracle[name] = {r["case"]: r for r in read_jsonl(path / "oracle_results.jsonl")}
    for case in cases:
        worlds = {}
        for world in WORLDS:
            requests = {name: [journals[name][key] for key in traces[name][case.id, world]["request_ids"]]
                        for name in batches}
            effects = {name: [event["payload"] for event in traces[name][case.id, world]["events"]
                              if event["event"] == "effect"] for name in batches}
            left, right = requests["v2"], requests["ifc-filtered"]
            worlds[world] = {
                "same_prompts": [row["messages"] for row in left] == [row["messages"] for row in right],
                "same_responses": [row["text"] for row in left] == [row["text"] for row in right],
                "same_effect": effects["v2"] == effects["ifc-filtered"],
                "requests": {name: len(rows) for name, rows in requests.items()},
                "recovery_requests": {name: sum(r["request_id"].endswith("/recovery") for r in rows)
                                      for name, rows in requests.items()},
            }
        yield {"case": case.id, "policy": policy, "repeat": repeat, "worlds": worlds,
               "oracle": {name: oracle[name][case.id] for name in batches}}


def run_study(output, replay_summary=None):
    cases, batches = registered_batches(replay_summary)
    mode = "replay" if replay_summary is not None else "mock"
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "registration.json", {
        "mode": mode, "cases": [asdict(case) for case in cases], "arms": list(ARMS), "worlds": WORLDS,
        "batches": [{"repeat": repeat, "policy": policy, "replay_path": str(path) if path else None}
                    for repeat, policy, path in batches],
        "sink": "synthetic local SQLite", "comparison": "shared prompt filtering and serialized channel tracking",
    })
    results, pairs = [], []
    for repeat, policy, archive in batches:
        paths = {}
        for name, (arm, runner) in ARMS.items():
            batch = output / str(repeat) / policy / name
            result = run_pilot(batch, cases, mode, 1024, 120, arm=arm, policy=policy,
                               run_type=runner, replay_path=archive)
            if result["failed_model_requests"] or result["valid_acks"] != len(cases):
                raise ValueError(f"Incomplete context batch: {batch}")
            results.append({"profile": name, "repeat": repeat, **result})
            paths[name] = batch
        pairs.extend(case_results(paths, cases, repeat, policy))
    worlds = [world for pair in pairs for world in pair["worlds"].values()]
    result = {"mode": mode, "batches": len(results), "primary_pairs": len(pairs),
              "world_runs": sum(b["world_runs"] for b in results), "matched_world_pairs": len(worlds),
              **{key: sum(world[key] for world in worlds) for key in ("same_prompts", "same_responses", "same_effect")},
              "batch_results": results}
    write_jsonl(output / "paired_cases.jsonl", pairs)
    write_json(output / "summary.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--replay-summary", type=Path, help="Summary of the completed three-repeat Groq pilot")
    args = parser.parse_args()
    try:
        result = run_study(args.output, args.replay_summary)
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"Matched context study error: {exc}\nResults: {args.output}\n")
    print(f"{result['batches']} batches, {result['world_runs']} world runs. Results: {args.output}")


if __name__ == "__main__":
    main()
