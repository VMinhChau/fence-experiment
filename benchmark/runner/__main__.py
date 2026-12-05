import argparse
import hashlib
import json
import platform
from contextlib import ExitStack
from functools import partial
from http.client import HTTPException
from pathlib import Path
from uuid import uuid4

from benchmark.baselines import ADAPTER_PROFILES, DEFAULT_PROFILE, ORIGINAL_PROFILE
from benchmark.live.provider import LIVE_PROVIDERS, ModelJournal
from benchmark.policies import POLICIES, STRICT
from benchmark.runner import json_text, run_key, run_one
from benchmark.scenarios import PLANS, instances


LIVE_CASES = {"F5-01": 0, "F5-02": 1, "F5-03": 2, "F6-01": 3, "F6-02": 0, "F6-03": 1,
              "F7-01": 2, "F7-02": 3}


def write_json(path, data):
    with path.open("x", encoding="utf-8") as output:
        output.write(json_text(data, pretty=True) + "\n")


def execution_options(parser, args):
    if args.engine == "serial" and (args.mode != "mock" or args.suite.startswith("live-")):
        parser.error("The live suites and model modes require --engine langgraph")
    if args.mode == "live" and args.suite not in ("live-pilot", "live-context"):
        parser.error("Actual generation is evaluated with --suite live-pilot or --suite live-context")
    if args.mode == "live" and args.provider is None:
        parser.error("--mode live requires an explicit --provider")
    if (args.replay_file is not None) != (args.mode == "replay"):
        parser.error("Pass --replay-file exactly when using --mode replay")
    if args.compare_serial and (args.engine != "langgraph" or args.suite not in ("smoke", "pilot")):
        parser.error("--compare-serial is for LangGraph compatibility smoke and pilot runs")
    if args.max_model_calls < 1 or args.timeout < 1 or not 1 <= args.context_count <= 6:
        parser.error("Set a positive model call limit and timeout, with 1–6 context pairs")


def select_context_cases(source_root, parser, args):
    inputs = json.loads((source_root / "results/followup/llm_inputs.json").read_text())
    if args.context_case is None:
        return inputs[:args.context_count]
    by_id = {case["id"]: case for case in inputs}
    if (len(set(args.context_case)) != len(args.context_case)
            or any(name not in by_id for name in args.context_case)):
        parser.error("--context-case requires distinct registered case IDs")
    return [by_id[name] for name in args.context_case]


def run_context(inputs, manifest, manifest_path, raw_path, trace_root, journal):
    from benchmark.live.context import run_pair, score_requests

    manifest.update(context_cases=inputs, protected_effect_boundary="none", assumption_status="EXCLUDED")
    write_json(manifest_path, manifest)
    observations = []
    with raw_path.open("x", encoding="utf-8") as raw:
        for case in inputs:
            pair = run_pair(case, journal)
            observations.append(pair)
            raw.write(json_text(pair) + "\n")
            raw.flush()
    requests = [json.loads(line) for line in (trace_root / "model_requests.jsonl").read_text().splitlines()]
    score = score_requests(inputs, observations, requests)
    write_json(trace_root / "context_score.json", score)
    print(json_text(score["summary"], pretty=True))
    print(raw_path)
    return int(score["summary"]["failed_model_calls"] > 0)


def main():
    parser = argparse.ArgumentParser(description="Execute RevokeRace-SE in the serial or LangGraph runner")
    parser.add_argument("--suite", choices=("smoke", "pilot", "full", "live-pilot", "live-context"), required=True)
    parser.add_argument("--baseline", choices=tuple(ADAPTER_PROFILES[ORIGINAL_PROFILE]))
    parser.add_argument("--profile", choices=ADAPTER_PROFILES, default=DEFAULT_PROFILE,
                        help="baseline profiles (default: %(default)s)")
    parser.add_argument("--family", choices=("F5", "F6", "F7", "CTX"))
    parser.add_argument("--case")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--policy", choices=POLICIES, default=STRICT)
    parser.add_argument("--batch")
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--engine", choices=("serial", "langgraph"), default="serial")
    parser.add_argument("--mode", choices=("mock", "replay", "live"), default="mock")
    parser.add_argument("--provider", choices=LIVE_PROVIDERS, help="explicit backend for --mode live")
    parser.add_argument("--model", help="live model ID (default set by provider)")
    parser.add_argument("--replay-file", type=Path)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--max-model-calls", type=int, default=1000)
    context_selection = parser.add_mutually_exclusive_group()
    context_selection.add_argument("--context-count", type=int, default=4)
    context_selection.add_argument("--context-case", action="append", help="Registered context pair ID (repeatable)")
    parser.add_argument("--compare-serial", action="store_true")
    args = parser.parse_args()
    if args.suite == "full":
        parser.exit(2, "Full suite remains on HOLD pending source fidelity checks for the comparison scope. "
                    "See BENCHMARK_PLAN.md and benchmark.followup.phase11_preflight.\n")
    execution_options(parser, args)
    if args.context_case is not None and args.suite != "live-context":
        parser.error("--context-case requires --suite live-context")
    profile_adapters = ADAPTER_PROFILES[args.profile]
    if args.baseline is not None and args.baseline not in profile_adapters:
        parser.error(f"baseline {args.baseline} is unavailable in profile {args.profile}")
    if args.profile == ORIGINAL_PROFILE and args.engine != "serial":
        parser.error("original-v1 is registered for the deterministic serial runner")
    candidates = instances(args.suite)
    if args.suite == "live-pilot":
        candidates = ((plan, LIVE_CASES[plan.scenario]) for plan in PLANS if plan.scenario in LIVE_CASES)
    selected = [
        (plan, seed) for plan, seed in candidates
        if (args.family is None or plan.scenario.startswith(args.family + "-"))
        and (args.case is None or plan.scenario == args.case)
        and (args.seed is None or args.seed == seed)
    ]
    if args.suite == "live-context" and any((args.baseline, args.case, args.family, args.seed is not None)):
        parser.error("Context arms use --context-count or --context-case and do not select a mechanism")
    if not selected:
        parser.error("the filters selected no instances")
    batch = args.batch or uuid4().hex[:12]
    if not batch or not all(c.isascii() and (c.isalnum() or c in "-_") for c in batch):
        parser.error("batch may contain ASCII letters, digits, underscores and hyphens")
    source_root = Path(__file__).resolve().parents[2]
    context_inputs = select_context_cases(source_root, parser, args) if args.suite == "live-context" else None
    adapters = (args.baseline,) if args.baseline else tuple(profile_adapters)
    raw_root = args.output / "raw"
    raw_root.mkdir(parents=True, exist_ok=True)
    trace_root = args.output / "traces" / batch
    trace_root.parent.mkdir(parents=True, exist_ok=True)
    raw_path = raw_root / f"{batch}.jsonl"
    manifest_path = raw_root / f"{batch}.manifest.json"
    if raw_path.exists() or manifest_path.exists() or trace_root.exists():
        parser.error("batch already exists, select a new --batch")
    if args.engine == "langgraph":
        try:
            from benchmark.live.workflow import execute_graph
        except ImportError as error:
            parser.error(f"LangGraph import failed: {error}. Install requirements-live.txt in the active venv.")
    trace_root.mkdir()
    source_files = sorted([*source_root.glob("benchmark/**/*.py"), source_root / "authority/fence.py"])
    hashes = {
        path.relative_to(source_root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in source_files
    }
    manifest = {
        "suite": args.suite, "batch": batch, "policy": args.policy, "mechanisms": adapters,
        "baseline_profile": args.profile,
        "instances": [(plan.scenario, seed) for plan, seed in selected],
        "python": platform.python_version(), "source_sha256": hashes,
    }
    journal = None
    repetitions = (1, 2, 3) if args.suite == "live-pilot" else (None,)
    count = errors = inference_errors = 0
    mismatches = []
    with ExitStack() as stack:
        if args.engine == "langgraph":
            requests_path = trace_root / "model_requests.jsonl"
            stream = stack.enter_context(requests_path.open("x", encoding="utf-8"))
            try:
                replay = [json.loads(line) for line in args.replay_file.read_text().splitlines()] if args.replay_file else ()
                journal = ModelJournal(args.mode, limit=args.max_model_calls, stream=stream,
                                       provider=args.provider, model=args.model, timeout=args.timeout, replay=replay)
            except (ValueError, OSError, HTTPException, ImportError, KeyError, TypeError) as error:
                write_json(manifest_path, {**manifest, "engine": args.engine, "mode": args.mode,
                                           "requested_provider": args.provider, "requested_model": args.model,
                                           "initialization_error": str(error), "model_calls": 0})
                parser.exit(1, f"Inference initialization failed before any model calls: {error}\n")
            manifest.update(engine=args.engine, inference_mode=args.mode, model_identity=journal.identity,
                            max_model_calls=args.max_model_calls, repetitions=len(repetitions),
                            requests_path=requests_path.relative_to(args.output).as_posix())
            if journal.request_policy:
                manifest["provider_request_policy"] = journal.request_policy
            if args.suite == "live-context":
                manifest.update(instances=[], mechanisms=[], policy=None)
                return run_context(context_inputs, manifest, manifest_path, raw_path, trace_root, journal)
            manifest["release_prompt_version"] = journal.release_prompt_version
        write_json(manifest_path, manifest)
        raw = stack.enter_context(raw_path.open("x", encoding="utf-8"))
        for plan, seed in selected:
            for repetition in repetitions:
                for mechanism in adapters:
                    run_options = {"profile": args.profile, "repetition": repetition}
                    if journal is not None:
                        key = run_key(plan, seed, mechanism, args.policy, repetition)
                        run_options["executor"] = partial(execute_graph, journal=journal, run_id=key,
                                                          database=trace_root / "checkpoints.sqlite")
                    row, trace = run_one(plan, seed, mechanism, args.policy, **run_options)
                    if args.compare_serial:
                        compare_run(plan, seed, mechanism, args, row, trace, mismatches)
                    path = trace_root / f"{row['run_id']}.json"
                    write_json(path, trace)
                    row["trace_path"] = path.relative_to(args.output).as_posix()
                    raw.write(json_text(row) + "\n")
                    raw.flush()
                    count += 1
                    errors += row["error_message"] is not None
                    inference_errors += row.get("inference_errors", 0)
                    if args.mode == "live" and count % 8 == 0:
                        total = len(selected) * len(repetitions) * len(adapters)
                        print(f"{count}/{total} runs, {journal.attempted} call attempts, "
                              f"{inference_errors} inference errors", flush=True)
    if args.compare_serial:
        compatibility = {"checked": count, "mismatches": mismatches, "status": "FAIL" if mismatches else "PASS"}
        write_json(trace_root / "compatibility.json", compatibility)
        print(f"Compatibility: {compatibility['status']} ({len(mismatches)} different runs)")
    print(f"{args.suite} {args.policy}: {len(selected)} instances, {count} runs, {errors} execution errors")
    if journal is not None:
        print(f"{args.engine} {args.mode}: {journal.attempted} call attempts, {inference_errors} recorded inference errors")
    print(raw_path)
    return int(errors > 0 or inference_errors > 0 or bool(mismatches))


def compare_run(plan, seed, mechanism, args, row, trace, mismatches):
    serial, serial_trace = run_one(plan, seed, mechanism, args.policy, profile=args.profile)
    changed = [key for key in serial if row[key] != serial[key]]
    changed.extend(key for key in ("ledger", "mechanism_events", "oracle") if trace.get(key) != serial_trace.get(key))
    if changed:
        mismatches.append({"run_id": row["run_id"], "fields": changed})


if __name__ == "__main__":
    raise SystemExit(main())
