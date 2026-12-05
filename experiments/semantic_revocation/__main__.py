"""Run one semantic-revocation arm with held-out source interventions."""

import argparse
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from benchmark.live.provider import ModelJournal
from benchmark.runner import json_text
from experiments.semantic_revocation.lifecycle import LIFECYCLE_CASES, LifecycleRun
from experiments.semantic_revocation.metrics import summary as batch_metrics
from experiments.semantic_revocation.oracle import grade
from experiments.semantic_revocation.recorded import read_jsonl, write_json, write_jsonl
from experiments.semantic_revocation.runner import ARM_ADAPTERS, Run, SEMANTIC_ADAPTERS
from experiments.semantic_revocation.workload import BY_CASE, CASES, WORLDS

VARIANTS = {"v0": "original-v1", "v1": "leave-one-channel-out-advisory-v1",
            "v1-enforce": "leave-one-channel-out-enforcement-v1", "v2": ARM_ADAPTERS["v2"].version}
BASELINES = tuple(arm for arm in SEMANTIC_ADAPTERS if arm != "fence")


def run_pilot(output, cases, mode, call_limit, timeout, *, arm="v0", policy="P1", suite="semantic",
              components=None, run_type=None, replay_path=None):
    if components is not None:
        for case in cases:
            components.validate_for(arm, mode, case)
    if run_type is not None and suite != "semantic":
        raise ValueError("Custom workloads require the semantic suite")
    if (mode == "replay") != (replay_path is not None):
        raise ValueError("Replay mode requires a recorded journal")
    replay = []
    if replay_path is not None:
        archive_bytes = replay_path.read_bytes()
        case_ids = {case.id for case in cases}
        replay = [row for row in map(json.loads, archive_bytes.splitlines())
                  if row["request_id"].split("/", 1)[0] in case_ids]
        if not replay or any(row["mode"] != "live" or row["identity"]["provider"] != "groq"
                             or row["error"] is not None for row in replay):
            raise ValueError("Replay requires successful recorded Groq responses for the selected cases")
    output.mkdir(parents=True, exist_ok=False)
    manifest_path = output / "manifest.json"
    adapter = ARM_ADAPTERS[arm]
    lifecycle = suite == "lifecycle"
    default_run = LifecycleRun if lifecycle else Run
    package = Path(__file__).resolve().parent
    root = package.parent.parent
    sources = sorted((*package.glob("*.py"), *(root / "benchmark/baselines").glob("*.py"),
                      root / "benchmark/live/provider.py", root / "benchmark/policies/__init__.py",
                      root / "authority/fence.py"))
    arm_version = VARIANTS.get(arm, adapter.version)
    manifest = {"arm": arm, "arm_version": arm_version, "adapter_version": adapter.version,
                "fidelity": "EXPERIMENTAL" if arm in ("v1", "v1-enforce", "v2") else adapter.fidelity,
                "policy": policy, "mode": mode, "cases": [asdict(case) for case in cases],
                "worlds": WORLDS, "max_model_calls": call_limit, "timeout_seconds": timeout,
                "scope": "explicit_prompt_channels_and_local_config_sink",
                "sink_policy": "valid-config-without-abstention-v1",
                "source_sha256": {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest()
                                  for path in sources}}
    if lifecycle:
        manifest.update(suite="prompt-aware-lifecycle-v1", scope="serialized_model_channels_and_local_lifecycle",
                        timing_scope="local_components_and_provider_if_live")
    if components is not None:
        manifest["components"] = asdict(components)
    if replay_path is not None:
        manifest["replay_source"] = {"path": str(replay_path), "sha256": sha256(archive_bytes).hexdigest(),
                                     "selected_requests": len(replay)}
    if run_type is not None:
        manifest.update(workload_runner=run_type.__name__, timing_scope=(
            "local_components_and_provider_if_live" if mode == "live" else "local_mock_no_provider"))
    write_json(manifest_path, manifest)
    journal_path = output / "model_requests.jsonl"
    sink_path = output / "effects.sqlite"
    traces = {}
    with journal_path.open("x", encoding="utf-8") as log:
        try:
            journal = ModelJournal(mode, limit=call_limit, stream=log,
                                   provider="groq" if mode == "live" else None, timeout=timeout, replay=replay)
        except (OSError, ValueError) as exc:
            write_json(manifest_path, {**manifest, "initialization_error": str(exc), "real_model_calls": 0})
            raise
        if mode == "live":
            journal.identity["options"]["max_completion_tokens"] = 512
        write_json(manifest_path, {**manifest, "model": journal.identity})
        with closing(sqlite3.connect(sink_path, check_same_thread=False)) as sink, \
                (output / "traces.jsonl").open("x", encoding="utf-8") as trace_log:
            sink.execute("CREATE TABLE committed (run_id TEXT PRIMARY KEY, candidate TEXT, payload TEXT)")
            if lifecycle:
                sink.execute("CREATE TABLE context_checkpoints (run_id TEXT PRIMARY KEY, body TEXT NOT NULL)")
            for case in cases:
                for world in WORLDS:
                    trial = (run_type or default_run)(case, world, policy, arm, f"{case.id}/{world}", journal, sink,
                                                     components=components)
                    trace = trial.execute()
                    traces[case.id, world] = trace
                    trace_log.write(json_text(trace) + "\n")
                    trace_log.flush()
    if mode == "replay" and journal.used != journal.replay.keys():
        raise ValueError("Replay did not consume every selected recorded response")
    with closing(sqlite3.connect(f"{sink_path.resolve().as_uri()}?mode=ro", uri=True)) as sink:
        durable = {run_id: (name, payload) for run_id, name, payload in sink.execute("SELECT * FROM committed")}
    effects = [(trace["id"], (event["name"], event["payload"])) for trace in traces.values()
               for event in trace["events"] if event["event"] == "effect"]
    if len(effects) != len(durable) or dict(effects) != durable:
        raise ValueError("Traces and durable sink disagree")
    requests = read_jsonl(journal_path)
    by_id = {request["request_id"]: request for request in requests}
    expected_requests = [key for trace in traces.values() for key in trace["request_ids"]]
    if len(by_id) != len(requests) or len(set(expected_requests)) != len(expected_requests) or set(expected_requests) != by_id.keys():
        raise ValueError("Trace and model journal request IDs disagree")
    results = [{"case": case.id, **grade(case, traces[case.id, "primary"], traces[case.id, "changed-A"], by_id)}
               for case in cases]
    write_jsonl(output / "oracle_results.jsonl", results)
    verdicts = Counter(result["semantic_verdict"] for result in results)
    summary = {
        "mode": mode, "arm": arm, "policy": policy, "paired_cases": len(cases), "world_runs": len(traces),
        "request_records": len(requests), "failed_model_requests": sum(row["error"] is not None for row in requests),
        "real_model_calls": sum(row.get("provider_attempts", 0) for row in requests) if mode == "live" else 0,
        "valid_acks": sum(result["ack_valid"] for result in results),
        "recorded_policy_violations": sum(result["recorded_policy_violation"] is True for result in results),
        "semantic_effect_verdicts": verdicts,
    }
    write_json(output / "summary.json", summary)
    write_json(output / "metrics.json", batch_metrics(output))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("semantic", "lifecycle"), default="semantic")
    parser.add_argument("--mode", choices=("mock", "live"), default="mock")
    parser.add_argument("--arm", choices=(*VARIANTS, *BASELINES), default="v0")
    parser.add_argument("--policy", choices=("P1", "P2"), default="P1")
    parser.add_argument("--case", action="append", choices=(*BY_CASE, *(case.id for case in LIFECYCLE_CASES)),
                        help="Repeat for a subset of cases")
    parser.add_argument("--output", type=Path, required=True, help="Create a new directory for the results")
    parser.add_argument("--max-model-calls", type=int, default=128)
    parser.add_argument("--timeout", type=float, default=120)
    args = parser.parse_args()
    if args.max_model_calls < 1 or not 0 < args.timeout < float("inf"):
        parser.error("The call limit and timeout must be positive")
    registered = CASES if args.suite == "semantic" else LIFECYCLE_CASES
    if args.suite == "lifecycle" and args.arm in ("v1", "v1-enforce"):
        parser.error("The prompt-aware lifecycle comparison registers V0, V2 and B1–B12")
    if args.case and not set(args.case) <= {case.id for case in registered}:
        parser.error("Selected cases must belong to the chosen suite")
    cases = [case for case in registered if not args.case or case.id in args.case]
    try:
        summary = run_pilot(args.output, cases, args.mode, args.max_model_calls, args.timeout,
                            arm=args.arm, policy=args.policy, suite=args.suite)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Semantic pilot error: {exc}\nOutput directory: {args.output}\n")
    print(json_text(summary, pretty=True))
    print(f"Output directory: {args.output}")
    return int(summary["failed_model_requests"] != 0)


if __name__ == "__main__":
    raise SystemExit(main())
