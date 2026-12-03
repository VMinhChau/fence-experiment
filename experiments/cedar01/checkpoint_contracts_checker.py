"""Check the paired checkpoint artifact against its release policy and durable ledger."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


RESULTS = Path(__file__).with_name("results")
POLICIES = ("current_effect", "original_read")
# Registered independently of the runner: candidate, optional witness, and optional second cut.
SCENARIOS = {
    "a_with_current_b": ("old-a", "old-b", None),
    "b_with_current_b": ("old-b", "old-b", None),
    "b_retired_after_rebind": ("old-b", "old-b", 1),
    "a_without_rebind": ("old-a", None, None),
}
INDEPENDENT_WITNESS_SCENARIOS = {
    "a_with_current_c": ("old-a", "witness-c", None),
    "b_with_current_c": ("old-b", "witness-c", None),
    "c_retired_after_rebind": ("old-b", "witness-c", 2),
    "b_with_own_witness": ("old-b", "old-b", None),
}
ORIGINS = {"old-a": 0, "old-b": 1}
ACCEPTED = "accepted"


def canonical(value: dict) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def verify_run(row: dict, reference: dict | None = None, *, independent_witness: bool = False) -> dict:
    case = row["case"]
    scenarios = INDEPENDENT_WITNESS_SCENARIOS if independent_witness else SCENARIOS
    if case not in scenarios:
        raise ValueError(f"Unknown case: {case}")
    candidate, rebind_to, second_cut = scenarios[case]
    return verify_schedule(row, reference, candidate=candidate, original_sources=ORIGINS,
                           rebind_to=rebind_to, second_cut=second_cut, verify_grants=independent_witness)


def verify_schedule(row: dict, reference: dict | None, *, candidate: str, original_sources: dict[str, int],
                    rebind_to: str | None, second_cut: int | None = None, verify_grants: bool = False) -> dict:
    case, policy = row["case"], row["policy"]
    if policy not in POLICIES:
        raise ValueError(f"Unknown policy: {policy}")
    origins = {**original_sources, "witness-c": 2} if rebind_to == "witness-c" else original_sources
    if reference is None:
        content = hashlib.sha256(b"ready").hexdigest()
        effect = {"effect_id": "release-R1", "operation": "PUBLISH_ARTIFACT", "target": "R1",
                  "outcome": content, "evidence": []}
    else:
        effect = reference["effect"]
        content = hashlib.sha256(effect["outcome"].encode()).hexdigest()
    wire = canonical(effect)
    original = original_sources[candidate]
    witness = origins[rebind_to or candidate]
    revoked = {0} if second_cut is None else {0, second_cut}
    if witness in revoked:
        expected = "stale_support"
    elif policy == "original_read" and original in revoked:
        expected = "retired_origin"
    else:
        expected = ACCEPTED

    findings = []
    actual_reads = {}
    for key, root in origins.items():
        read = {"candidate": key, "root": root, "epoch": 0, "content_sha256": content}
        receipt = hashlib.sha256(canonical(read).encode()).hexdigest()
        actual_reads[key] = {**read, "receipt_sha256": receipt}
    if row["adapter_reads"] != actual_reads:
        findings.append("source_receipt_mismatch")
    if row["candidate"] != candidate:
        findings.append("candidate_selection_mismatch")
    if row["approved_envelopes"] != dict.fromkeys(original_sources, wire):
        findings.append("approval_bytes_mismatch")

    schedule = [("CUT", "0", None, None), ("ACK", "0", None, None)]
    if rebind_to == "witness-c":
        schedule.append(("WITNESS_READ", rebind_to, actual_reads[rebind_to]["receipt_sha256"], None))
    if rebind_to:
        schedule.append(("REBIND", candidate, rebind_to, wire))
    if second_cut is not None:
        schedule.extend([("CUT", str(second_cut), None, None), ("ACK", str(second_cut), None, None)])
    if verify_grants:
        expected_rebind = {"previous_grant": f"{original}@0/{candidate}",
                           "current_grant": f"{witness}@0/{candidate}", "action_digest": f"sha256:{content}"}
        if row["rebind"] != expected_rebind:
            findings.append("grant_binding_mismatch")
    sequence = len(schedule) + 1
    journal = row["journal"]
    actual_schedule = [(entry["kind"], entry["subject"], entry["result"], entry["envelope"])
                       for entry in journal if entry["kind"] != "ATTEMPT"]
    attempts = [entry for entry in journal if entry["kind"] == "ATTEMPT"]
    if (actual_schedule != schedule or [entry["seq"] for entry in journal] != list(range(1, len(journal) + 1))
            or len(attempts) != 1 or attempts[0]["seq"] != sequence or journal[-1]["kind"] != "ATTEMPT"):
        findings.append("event_order_mismatch")
    if any(entry["subject"] != candidate or entry["envelope"] != wire for entry in attempts):
        findings.append("attempt_binding_mismatch")
    if any(entry["result"] == ACCEPTED for entry in attempts) and expected != ACCEPTED:
        findings.append("unauthorized_acceptance")
    elif expected == ACCEPTED and len(attempts) == 1 and attempts[0]["result"] != ACCEPTED:
        findings.append("eligible_candidate_denied")
    elif len(attempts) == 1 and attempts[0]["result"] != expected:
        findings.append("wrong_rejection_reason")

    ledger = row["durable_effects"]
    expected_ledger = ([{"id": effect["effect_id"], "candidate": candidate, "envelope": wire, "seq": sequence}]
                       if expected == ACCEPTED else [])
    if ledger != expected_ledger:
        findings.append("effect_ledger_mismatch")

    # Controls for the two common projections that omit part of the evidence.
    verdict_matches = len(attempts) == 1 and attempts[0]["result"] == expected
    payload_matches = [effect["envelope"] for effect in ledger] == [effect["envelope"] for effect in expected_ledger]
    return {"case": case, "policy": policy, "expected": expected, "passed": not findings, "findings": findings,
            "verdict_only_passed": verdict_matches, "payload_only_passed": payload_matches,
            "ledger_rows": len(ledger)}


def verify(report: dict) -> dict:
    rows = [verify_run(row) for row in report["runs"]]
    keys = {(row["case"], row["policy"]) for row in rows}
    expected = {(case, policy) for case in SCENARIOS for policy in POLICIES}
    complete = len(rows) == len(expected) and keys == expected
    return {"passed": complete and all(row["passed"] for row in rows), "complete_paired_suite": complete,
            "checked_runs": len(rows), "ledger_rows": sum(row["ledger_rows"] for row in rows), "runs": rows}


def verify_corpus(report: dict, reference: dict, *, independent_witness: bool = False) -> dict:
    fixtures = {row["scenario_id"]: row for row in reference["workloads"]}
    scenarios = INDEPENDENT_WITNESS_SCENARIOS if independent_witness else SCENARIOS
    expected = {(key, case, policy) for key in fixtures for case in scenarios for policy in POLICIES}
    rows = [{"workload": row["workload"], **verify_run(row, fixtures[row["workload"]],
                                                     independent_witness=independent_witness)}
            for row in report["runs"]]
    keys = {(row["workload"], row["case"], row["policy"]) for row in rows}
    complete = (bool(expected) and len(fixtures) == len(reference["workloads"])
                and len(rows) == len(expected) and keys == expected)
    return {"passed": complete and all(row["passed"] for row in rows), "complete_paired_suite": complete,
            "checked_runs": len(rows), "ledger_rows": sum(row["ledger_rows"] for row in rows), "runs": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", nargs="?", type=Path, default=RESULTS / "cedar01_checkpoint_contracts.json")
    parser.add_argument("--reference", type=Path, help="Frozen external workload manifest")
    parser.add_argument("--independent-witness", action="store_true", help="Check the independent witness cohort")
    args = parser.parse_args()
    if args.independent_witness and args.reference is None:
        parser.error("--independent-witness requires --reference")
    try:
        trace = json.loads(args.trace.read_text(encoding="utf-8"))
        if args.reference:
            source = args.reference.read_bytes()
            if args.independent_witness and trace["reference_sha256"] != hashlib.sha256(source).hexdigest():
                raise ValueError("Trace reference hash differs from the supplied manifest")
            outcome = verify_corpus(trace, json.loads(source), independent_witness=args.independent_witness)
        else:
            outcome = verify(trace)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"Invalid trace: {error}\n")
    print(json.dumps(outcome, indent=2))
    if not outcome["passed"]:
        parser.exit(1)


if __name__ == "__main__":
    main()
