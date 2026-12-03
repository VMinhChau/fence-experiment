"""Measure safe audit coverage when original-read receipts are recovered selectively."""

from __future__ import annotations

import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path

from .checkpoint_artifact import REFERENCE
from .checkpoint_origin_observability import DEFAULT_TRACE, current_observation, verify


def classify(record: dict, receipt: dict | None) -> bool | None:
    """Use a trusted run-local receipt and the checked single-sink authority history."""
    if receipt is None:
        return None
    if receipt["candidate"] != record["candidate"]:
        raise ValueError("The source receipt is for a different candidate")
    write, = record["durable_effects"]
    retired_roots = {
        int(event["subject"]) for event in record["journal"]
        if event["kind"] == "CUT" and event["seq"] < write["seq"]
    }
    return receipt["root"] not in retired_roots


def evaluate(trace: dict, reference: bytes, *, check_signatures: bool = False) -> dict:
    verified = verify(trace, reference, check_signatures=check_signatures)
    gold = {
        (witness["workload"], case): label == "accepted"
        for witness in verified["witnesses"]
        for case, label in witness["original_read_decisions"].items()
    }
    rows = [row for row in trace["runs"] if row["policy"] == "current_effect"]
    by_case = []
    for row in rows:
        observed = current_observation(row)
        receipt = row["adapter_reads"][row["candidate"]]
        label = gold[(row["workload"], row["case"])]
        by_case.append({
            "workload": row["workload"], "history": row["case"], "reference": label,
            "with_receipt": classify(observed, receipt),
            "without_receipt": classify(observed, None),
        })

    records = range(len(by_case))
    budgets = []
    for budget in range(len(by_case) + 1):
        subsets = 0
        minimum_coverage = len(by_case)
        maximum_coverage = 0
        maximum_errors = 0
        for positions in combinations(records, budget):
            recovered = set(positions)
            decisions = [case["with_receipt" if i in recovered else "without_receipt"]
                         for i, case in enumerate(by_case)]
            coverage = sum(decision is not None for decision in decisions)
            errors = sum(decision is not None and decision != case["reference"]
                         for case, decision in zip(by_case, decisions))
            subsets += 1
            minimum_coverage = min(minimum_coverage, coverage)
            maximum_coverage = max(maximum_coverage, coverage)
            maximum_errors = max(maximum_errors, errors)
        budgets.append({
            "recovered_receipts": budget, "subsets": subsets,
            "minimum_coverage": minimum_coverage, "maximum_coverage": maximum_coverage,
            "maximum_errors": maximum_errors,
        })
    return {"current_effect_writes": len(rows), "budgets": budgets, "cases": by_case}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, default=DEFAULT_TRACE)
    parser.add_argument("--reference", type=Path, default=REFERENCE)
    parser.add_argument("--verify-signatures", action="store_true")
    args = parser.parse_args()

    trace, reference = args.trace.read_bytes(), args.reference.read_bytes()
    result = evaluate(json.loads(trace), reference, check_signatures=args.verify_signatures)
    print(json.dumps({"trace_sha256": hashlib.sha256(trace).hexdigest(), **result}, indent=2))


if __name__ == "__main__":
    main()
