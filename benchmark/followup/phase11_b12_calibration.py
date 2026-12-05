"""Compare the main B12 matrix with the normal release path backed by SQLite."""

import argparse
from collections import Counter, defaultdict
import gzip
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.baselines.fidelity import SourceScopedDisclosure
from benchmark.followup.b12_durable_release import DurableDisclosureSink, ReopenedDisclosureSink
from benchmark.followup.b7_reader_conformance import policy_for
from benchmark.followup.phase11_preflight import archived_metrics, comparison_metrics, matrix
from benchmark.followup.suite import simulate
from benchmark.oracle import assess
from benchmark.policies import POLICIES
from benchmark.runner import json_text
from benchmark.scenarios import INITIAL
from benchmark.scheduler import execute


def execute_arm(plan, seed, scheduled, policy, sink=None):
    adapter = SourceScopedDisclosure(policy_for(plan, policy), INITIAL)
    if scheduled["runner"] == "serial":
        return execute(plan, seed, adapter, release_sink=sink)
    return simulate(plan, scheduled["events"], adapter, release_sink=sink)


def evaluate(case, seed, schedule, policy, sink):
    plan = case["plan"]
    legacy = execute_arm(plan, seed, schedule, policy)
    candidate = execute_arm(plan, seed, schedule, policy, sink)
    same = legacy.ledger == candidate.ledger and legacy.runtime == candidate.runtime
    verdict = assess(case["gold"], policy, candidate.ledger)
    state = sink.snapshot()
    emitted = [event["envelope"] for event in candidate.ledger if event["kind"] == "effect"]
    stored = [json.loads(envelope) for envelope, in state["effects"]]
    barriers = [(event["root"], event["epoch"]) for event in candidate.ledger if event["kind"] == "barrier"]
    persisted = emitted == stored and barriers == state["fences"] and not state["balances"]
    row = {"scenario_id": plan.scenario, "seed": seed, "policy": policy,
           "mechanism": SourceScopedDisclosure.mechanism_id, "version": DurableDisclosureSink.version,
           "fidelity": SourceScopedDisclosure.fidelity, "ack_contract": SourceScopedDisclosure.ack_kind,
           "ack": verdict.ack_status, "post_ack_violation": verdict.violation,
           "retained": len(verdict.retained), "regenerated": len(verdict.regenerated),
           "effects": len(verdict.effects), "replay_source_reads": candidate.replay_reads,
           "functional_errors": sum(not effect["functional"] for effect in verdict.effects),
           "same_ledger_and_decisions": same, "persisted_matches_ledger": persisted}
    trace = {"run": row, "ledger": candidate.ledger, "decisions": candidate.runtime, "persisted": state}
    if not same:
        trace.update(legacy_ledger=legacy.ledger, legacy_decisions=legacy.runtime)
    return row, trace


def run(output, results):
    registered = matrix()
    archived = archived_metrics(results, SourceScopedDisclosure.mechanism_id)
    output.mkdir(parents=True, exist_ok=False)
    registration = {"scope": "synthetic-release-ledger-main", "mode": "G2-B12-calibration", "policies": POLICIES,
                    "legacy_version": SourceScopedDisclosure.version, "candidate_version": DurableDisclosureSink.version,
                    "candidate_fidelity": SourceScopedDisclosure.fidelity, "main_cases": registered["main_cases"],
                    "source_sha256": registered["source_sha256"], "configured_source_budgets": []}
    (output / "registration.json").write_text(json_text(registration, pretty=True) + "\n", encoding="utf-8")
    groups = defaultdict(Counter)
    compared = set()
    failed = []
    with TemporaryDirectory() as temporary, (output / "runs.jsonl").open("x", encoding="utf-8") as records:
        with (output / "traces.jsonl.gz").open("xb") as stored:
            with gzip.GzipFile(fileobj=stored, filename="", mode="wb", mtime=0) as traces:
                for case in registered["main_cases"]:
                    name = case["plan"].scenario
                    family = name.split("-")[0]
                    for (seed, schedule), policy in product(case["schedules"].items(), POLICIES):
                        key = (name, seed, policy)
                        sink = ReopenedDisclosureSink(Path(temporary) / f"{name}-{seed}-{policy}.sqlite")
                        row, trace = evaluate(case, seed, schedule, policy, sink)
                        row["archive_match"] = None
                        if key in archived:
                            compared.add(key)
                            row["archive_match"] = comparison_metrics(row) == archived[key]
                        if not (row["same_ledger_and_decisions"] and row["persisted_matches_ledger"]
                                and row["archive_match"] is not False and row["ack"] == "VALID"
                                and not row["functional_errors"]):
                            failed.append(key)
                        records.write(json_text(row) + "\n")
                        traces.write((json_text(trace) + "\n").encode())
                        groups[family].update(pairs=1, equal_pairs=row["same_ledger_and_decisions"],
                                              persisted_matches=row["persisted_matches_ledger"],
                                              archived_keys=int(row["archive_match"] is not None),
                                              archived_matches=int(row["archive_match"] is True), effects=row["effects"])
    if compared != archived.keys():
        raise ValueError("Unmatched B12 archive keys")
    totals = Counter()
    for group in groups.values():
        totals.update(group)
    summary = {"totals": totals, "by_family": groups, "failed_checks": failed, "model_calls": 0,
               "candidate_version": DurableDisclosureSink.version,
               "decision": "CALIBRATED_MAIN_PROFILE" if not failed else "HOLD"}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"B12 main calibration: {totals['equal_pairs']}/{totals['pairs']} equal pairs, "
          f"{totals['archived_matches']}/{totals['archived_keys']} archived matches, {len(failed)} failed checks")
    return int(bool(failed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--results", type=Path, default=Path("results"))
    args = parser.parse_args()
    return run(args.output, args.results)


if __name__ == "__main__":
    raise SystemExit(main())
