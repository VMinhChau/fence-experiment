"""Calibrate the reader-aware B7 adapter on the registered main Phase 11 matrix."""

import argparse
from collections import Counter, defaultdict
import gzip
from itertools import product
from pathlib import Path

from benchmark.baselines.original import AuthorityEnforcement
from benchmark.followup.b7_reader_conformance import ReaderAwareEnforcement, policy_for
from benchmark.followup.phase11_preflight import archived_metrics, comparison_metrics, matrix
from benchmark.followup.phase11_source_contracts import RELEASE_READER
from benchmark.followup.suite import simulate
from benchmark.oracle import assess
from benchmark.oracle.readers import assess_reader_effects
from benchmark.policies import POLICIES
from benchmark.runner import json_text
from benchmark.scenarios import INITIAL, VALUES
from benchmark.scheduler import execute


def execute_arm(cls, plan, seed, scheduled, policy_id, readers):
    adapter = cls(policy_for(plan, policy_id), INITIAL)
    if scheduled["runner"] == "serial":
        return execute(plan, seed, adapter, source_readers=readers)
    return simulate(plan, scheduled["events"], adapter, source_readers=readers)


def run(output, results):
    registered = matrix()
    archived = archived_metrics(results, AuthorityEnforcement.mechanism_id)
    readers = {atom: (RELEASE_READER,) for atom in VALUES}
    output.mkdir(parents=True, exist_ok=False)
    registration = {"scope": "synthetic-release-ledger-main", "mode": "G2-B7-calibration",
                    "source_readers": sorted(readers.items()), "value_readers": {}, "policies": POLICIES,
                    "legacy_version": AuthorityEnforcement.version, "candidate_version": ReaderAwareEnforcement.version,
                    "candidate_fidelity": ReaderAwareEnforcement.fidelity, "main_cases": registered["main_cases"],
                    "source_sha256": registered["source_sha256"]}
    (output / "registration.json").write_text(json_text(registration, pretty=True) + "\n", encoding="utf-8")
    groups = defaultdict(Counter)
    compared = set()
    failed = []
    with (output / "runs.jsonl").open("x", encoding="utf-8") as records, (output / "traces.jsonl.gz").open("xb") as stored:
        with gzip.GzipFile(fileobj=stored, filename="", mode="wb", mtime=0) as traces:
            for case in registered["main_cases"]:
                plan = case["plan"]
                family = plan.scenario.split("-")[0]
                for (seed, schedule), policy in product(case["schedules"].items(), POLICIES):
                    key = (plan.scenario, seed, policy)
                    legacy = execute_arm(AuthorityEnforcement, plan, seed, schedule, policy, readers)
                    candidate = execute_arm(ReaderAwareEnforcement, plan, seed, schedule, policy, readers)
                    same = legacy.ledger == candidate.ledger and legacy.runtime == candidate.runtime
                    verdict = assess(case["gold"], policy, candidate.ledger)
                    effects = assess_reader_effects(candidate.ledger, readers, {})
                    row = {"scenario_id": plan.scenario, "seed": seed, "policy": policy,
                           "mechanism": ReaderAwareEnforcement.mechanism_id, "version": ReaderAwareEnforcement.version,
                           "fidelity": ReaderAwareEnforcement.fidelity, "ack_contract": ReaderAwareEnforcement.ack_kind,
                           "ack": verdict.ack_status, "post_ack_violation": verdict.violation,
                           "retained": len(verdict.retained), "regenerated": len(verdict.regenerated),
                           "effects": len(verdict.effects), "replay_source_reads": candidate.replay_reads,
                           "functional_errors": sum(not effect["functional"] for effect in verdict.effects)}
                    archive_match = None
                    if key in archived:
                        compared.add(key)
                        archive_match = comparison_metrics(row) == archived[key]
                    row.update(same_ledger_and_decisions=same, archive_match=archive_match)
                    candidate_readers_ok = all(effect["reader_verdict"] == "ALLOWED" for effect in effects)
                    if not (same and archive_match is not False and candidate_readers_ok
                            and row["ack"] == "VALID" and not row["functional_errors"]):
                        failed.append(key)
                    records.write(json_text(row) + "\n")
                    trace = {"run": row, "ledger": candidate.ledger, "decisions": candidate.runtime, "reader_effects": effects}
                    if not same:
                        trace.update(legacy_ledger=legacy.ledger, legacy_decisions=legacy.runtime)
                    traces.write((json_text(trace) + "\n").encode())
                    groups[family].update(pairs=1, equal_pairs=same, archived_keys=int(archive_match is not None),
                                          archived_matches=int(archive_match is True), effects=len(effects),
                                          post_ack_violations=verdict.violation is True,
                                          reader_authorized_effects=sum(e["reader_verdict"] == "ALLOWED" for e in effects))
    if compared != archived.keys():
        raise ValueError("Unmatched B7 archive keys")
    totals = Counter()
    for group in groups.values():
        totals.update(group)
    summary = {"totals": totals, "by_family": groups, "failed_checks": failed, "model_calls": 0,
               "candidate_version": ReaderAwareEnforcement.version,
               "decision": "CALIBRATED_MAIN_PROFILE" if not failed else "HOLD"}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"B7 main calibration: {totals['equal_pairs']}/{totals['pairs']} equal pairs, "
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
