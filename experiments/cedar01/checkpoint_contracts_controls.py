"""Measure which offline trace faults the checkpoint checker detects."""

from __future__ import annotations

import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path

from .checkpoint_contracts_checker import RESULTS, canonical, verify, verify_run


def change_verdict(row: dict, verdict: str) -> None:
    attempt = row["journal"][-1]
    attempt["result"] = verdict
    row["decision"] = verdict
    row["durable_effects"] = []
    if verdict == "accepted":
        row["durable_effects"].append({"id": "release-R1", "candidate": attempt["subject"],
                                       "envelope": attempt["envelope"], "seq": attempt["seq"]})


def test_controls(report: dict) -> list[dict]:
    base = {(row["case"], row["policy"]): row for row in report["runs"]}
    a = ("a_with_current_b", "current_effect")
    b = ("b_with_current_b", "original_read")
    retired = ("a_with_current_b", "original_read")
    controls = []

    def check(name: str, row: dict, expected_finding: str) -> None:
        outcome = verify_run(row)
        if outcome["passed"] or expected_finding not in outcome["findings"]:
            raise AssertionError(f"{name} did not exercise {expected_finding}: {outcome}")
        controls.append({"control": name, **outcome})

    for name, key in (
        ("accept_retired_origin", retired),
        ("accept_revoked_witness", ("b_retired_after_rebind", "current_effect")),
        ("accept_without_rebind", ("a_without_rebind", "current_effect")),
    ):
        row = deepcopy(base[key])
        change_verdict(row, "accepted")
        check(name, row, "unauthorized_acceptance")

    row = deepcopy(base[b])
    change_verdict(row, "stale_support")
    check("deny_independent_candidate", row, "eligible_candidate_denied")

    row = deepcopy(base[b])
    row["durable_effects"][0]["candidate"] = "old-a"
    check("substitute_candidate_same_bytes", row, "effect_ledger_mismatch")

    row = deepcopy(base[b])
    row["durable_effects"].clear()
    check("missing_accepted_write", row, "effect_ledger_mismatch")

    row = deepcopy(base[b])
    row["durable_effects"].append(dict(row["durable_effects"][0]))
    check("duplicate_write_record", row, "effect_ledger_mismatch")

    row = deepcopy(base[b])
    attempt = row["journal"][-1]
    row["journal"].append({**attempt, "seq": attempt["seq"] + 1, "subject": "old-a"})
    check("extra_attempt_after_valid_write", row, "event_order_mismatch")

    row = deepcopy(base[a])
    journal = row["journal"]
    journal.insert(1, journal.pop())
    for sequence, event in enumerate(journal, start=1):
        event["seq"] = sequence
    row["durable_effects"][0]["seq"] = 2
    check("attempt_before_ack", row, "event_order_mismatch")

    row = deepcopy(base[b])
    effect = json.loads(row["approved_envelopes"]["old-b"])
    effect["target"] = "R2"
    wire = canonical(effect)
    row["effect_sha256"] = hashlib.sha256(wire.encode()).hexdigest()
    row["approved_envelopes"] = dict.fromkeys(row["approved_envelopes"], wire)
    for event in row["journal"]:
        if event["envelope"] is not None:
            event["envelope"] = wire
    row["durable_effects"][0]["envelope"] = wire
    check("different_target_with_matching_digest", row, "approval_bytes_mismatch")

    row = deepcopy(base[retired])
    read = row["adapter_reads"]["old-a"]
    read["root"] = 1
    body = {key: value for key, value in read.items() if key != "receipt_sha256"}
    read["receipt_sha256"] = hashlib.sha256(canonical(body).encode()).hexdigest()
    check("different_origin_with_matching_receipt_digest", row, "source_receipt_mismatch")

    row = deepcopy(base[a])
    row["policy"] = "original_read"
    check("score_under_other_policy", row, "unauthorized_acceptance")

    return controls


def candidate_substitution_controls(report: dict, reference: dict) -> list[dict]:
    fixtures = {item["scenario_id"]: item for item in reference["workloads"]}
    controls = []
    for row in report["runs"]:
        if (row["case"], row["policy"]) != ("b_with_current_b", "original_read"):
            continue
        changed = {**row, "durable_effects": [{**row["durable_effects"][0], "candidate": "old-a"}]}
        result = verify_run(changed, fixtures[row["workload"]])
        if (result["findings"] != ["effect_ledger_mismatch"] or not result["verdict_only_passed"]
                or not result["payload_only_passed"]):
            raise AssertionError(f"Expected only the candidate binding to have changed for {row['workload']}")
        controls.append({"workload": row["workload"], **result})
    return controls


def evaluate(report: dict) -> dict:
    clean = verify(report)
    if not clean["passed"]:
        raise ValueError("Controls must start from a conforming complete trace")
    minimal = {"runs": [{key: row[key] for key in (
        "case", "policy", "candidate", "approved_envelopes", "adapter_reads", "journal", "durable_effects"
    )} for row in report["runs"]]}
    if verify(minimal) != clean:
        raise AssertionError("The standalone checker depended on runner summaries")
    controls = test_controls(report)
    copied = deepcopy(report)
    copied["runs"][0] = deepcopy(copied["runs"][1])
    if verify(copied)["complete_paired_suite"]:
        raise AssertionError("Replacing a policy arm with a duplicate must fail the suite check")
    return {"reference": clean, "runner_summaries_ignored": True, "trace_controls_detected": len(controls),
            "missed_by_verdict_only": sum(row["verdict_only_passed"] for row in controls),
            "missed_by_payload_only": sum(row["payload_only_passed"] for row in controls),
            "duplicate_policy_arm_detected": True, "trace_controls": controls}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", nargs="?", type=Path, default=RESULTS / "cedar01_checkpoint_contracts.json")
    parser.add_argument("--output", type=Path, default=RESULTS / "cedar01_checkpoint_contracts_checker.json")
    args = parser.parse_args()
    content = args.trace.read_bytes()
    result = evaluate(json.loads(content))
    result["reference_sha256"] = hashlib.sha256(content).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for key in ("trace_controls_detected", "missed_by_verdict_only", "missed_by_payload_only"):
        print(f"{key}: {result[key]}")
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
