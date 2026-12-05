"""Finish missing batches from an interrupted 10A.H pilot in a fresh directory."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from os.path import relpath
from pathlib import Path

from experiments.semantic_revocation.__main__ import run_pilot
from experiments.semantic_revocation.context_study import ContextRun, PROFILES
from experiments.semantic_revocation.recorded import write_json
from experiments.semantic_revocation.workload import WORLDS


def load(path):
    return json.loads(path.read_text())


def completed(path, *, pairs):
    files = ("summary.json", "metrics.json", "manifest.json", "oracle_results.jsonl",
             "traces.jsonl", "model_requests.jsonl", "effects.sqlite")
    if not all((path / name).is_file() for name in files):
        return None
    try:
        summary = load(path / "summary.json")
        load(path / "metrics.json")
    except json.JSONDecodeError:
        return None
    if (summary["paired_cases"] != pairs or summary["world_runs"] != pairs * len(WORLDS)
            or summary["valid_acks"] != pairs or summary["failed_model_requests"]):
        return None
    return summary


def prior_archives(source, registration):
    archives = []
    source = source.resolve()
    while source not in archives:
        if load(source / "registration.json") != registration:
            raise ValueError(f"A resumed archive has a different registration: {source}")
        archives.append(source)
        plan = source / "resume_plan.json"
        if not plan.is_file():
            return archives
        source = (source / load(plan)["source"]).resolve()
    raise ValueError("The resume plan contains a cycle")


def resume(source, output):
    registration = load(source / "registration.json")
    cases, policies, arms = PROFILES["pilot"]
    mode = registration["mode"]
    if (registration["profile"] != "pilot" or registration["arms"] != list(arms)
            or registration["policies"] != list(policies) or registration["worlds"] != list(WORLDS)
            or registration["cases"] != [asdict(case) for case in cases] or mode not in ("mock", "live")):
        raise ValueError("The saved registration differs from the 10A.H pilot")
    limit = registration["max_model_calls_per_batch"]
    timeout = registration["timeout_seconds"]
    root = Path(__file__).resolve().parent.parent
    archives = prior_archives(source, registration)
    pending, reused = [], {}
    for repeat in range(1, registration["repeats"] + 1):
        for policy in policies:
            for arm in arms:
                key = (repeat, policy, arm)
                for archive in archives:
                    batch = archive / str(repeat) / policy / arm
                    summary = completed(batch, pairs=len(cases))
                    if summary is not None:
                        break
                if summary is None:
                    pending.append(key)
                    continue
                manifest = load(batch / "manifest.json")
                if (summary["arm"], summary["policy"], summary["mode"]) != (arm, policy, mode):
                    raise ValueError(f"Batch identity differs from registration: {batch}")
                if any(sha256((root / name).read_bytes()).hexdigest() != digest
                       for name, digest in manifest["source_sha256"].items()):
                    raise ValueError(f"Experiment source differs from completed batch: {batch}")
                reused[key] = {**summary, "repeat": repeat, "reused": True,
                               "batch_path": relpath(batch, output)}

    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "registration.json", registration)
    write_json(output / "resume_plan.json", {"source": relpath(source, output),
                                             "reused": list(reused), "pending": pending})
    print(f"Reusing {len(reused)} batches. Running {len(pending)} pending batches.", flush=True)
    results = list(reused.values())
    for repeat, policy, arm in pending:
        batch = output / str(repeat) / policy / arm
        print(f"Running {repeat}/{policy}/{arm}", flush=True)
        run_pilot(batch, cases, mode, limit, timeout, arm=arm, policy=policy, run_type=ContextRun)
        summary = completed(batch, pairs=len(cases))
        if summary is None:
            raise ValueError(f"Incomplete context batch: {batch}")
        results.append({**summary, "repeat": repeat, "reused": False, "batch_path": relpath(batch, output)})
    result = {"mode": mode, "profile": "pilot", "batches": len(results), "reused_batches": len(reused),
              "world_runs": sum(batch["world_runs"] for batch in results),
              "primary_pairs": sum(batch["paired_cases"] for batch in results), "batch_results": results}
    write_json(output / "summary.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Interrupted pilot directory")
    parser.add_argument("--output", type=Path, required=True, help="New directory for pending batches")
    args = parser.parse_args()
    try:
        result = resume(args.source, args.output)
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"Context pilot resume error: {exc}\nResults: {args.output}\n")
    print(f"{result['batches']} batches, {result['world_runs']} world runs. Results: {args.output}")


if __name__ == "__main__":
    main()
