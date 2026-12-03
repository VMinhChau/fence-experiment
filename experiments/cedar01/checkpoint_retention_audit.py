"""Calibrate post-ACK retention claims against the evidence an auditor can see."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

from .checkpoint_artifact import REFERENCE
from .checkpoint_contracts_checker import canonical
from .checkpoint_evidence_bounds import PUBLIC_TRACE_AUDIT, bound_count, openhands_views, read_complete_trace
from .checkpoint_origin_observability import DEFAULT_TRACE, current_observation, verify


def coverage_frontier(observations: list[tuple[str, bool]]) -> list[dict]:
    """Compute the exact minimum errors for each feasible number of definitive labels."""
    classes: dict[str, Counter] = {}
    for observation, truth in observations:
        classes.setdefault(observation, Counter())[truth] += 1

    frontier = {0: 0}
    for labels in classes.values():
        size = labels[False] + labels[True]
        errors = min(labels[False], labels[True])
        # An observation-only auditor gives the entire class one label, or abstains on it.
        labeled = {coverage + size: old_errors + errors for coverage, old_errors in frontier.items()}
        for coverage, new_errors in labeled.items():
            frontier[coverage] = min(frontier.get(coverage, new_errors), new_errors)
    return [{"definitive_labels": coverage, "minimum_errors": errors}
            for coverage, errors in sorted(frontier.items())]


def evaluate(trace: dict, reference: bytes, public: dict, *, check_signatures: bool = False) -> dict:
    conformance = verify(trace, reference, check_signatures=check_signatures)
    rows = [row for row in trace["runs"] if row["policy"] == "current_effect"]
    complete = [read_complete_trace(row) for row in rows]
    without_origin = [replace(evidence, original_reads_live=None) for evidence in complete]
    current_records = []
    approval_grant_records = []
    full_records = []
    for row, evidence in zip(rows, complete):
        truth = evidence.retention()
        if truth is None:
            raise ValueError("Archived calibration labels require complete trusted evidence")
        current = current_observation(row)
        # This cohort has exactly one rebind. The checked preceding grant is the approval grant.
        previous_grant = row["rebind"]["previous_grant"]
        source = previous_grant.split("@", 1)[0]
        retired = {event["subject"] for event in row["journal"] if event["kind"] == "ACK"}
        if (source not in retired) != truth:
            raise ValueError("The trusted approval-time grant disagreed with the original read")
        original_receipt = row["adapter_reads"][row["candidate"]]
        current_records.append((canonical(current), truth))
        approval_grant_records.append((canonical({**current, "approval_grant": previous_grant}), truth))
        full_records.append((canonical({**current, "original_receipt": original_receipt}), truth))

    current_frontier = coverage_frontier(current_records)
    full_frontier = coverage_frontier(full_records)
    commits = sum(evidence.committed is True for evidence in complete)
    return {
        "controlled": {
            "checked_runs_both_policies": conformance["checked_runs"],
            "durable_writes_both_policies": conformance["durable_writes"],
            "current_effect_writes": commits,
            "full_evidence": bound_count(complete),
            "current_only_evidence": bound_count(without_origin),
            "false_retentions_if_every_commit_counts": sum(
                evidence.committed is True and evidence.retention() is False for evidence in complete),
            "current_only_coverage_frontier": current_frontier,
            "with_trusted_approval_grant_coverage_frontier": coverage_frontier(approval_grant_records),
            "with_original_receipts_coverage_frontier": full_frontier,
        },
        "public_openhands": openhands_views(public),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, default=DEFAULT_TRACE)
    parser.add_argument("--reference", type=Path, default=REFERENCE)
    parser.add_argument("--public-audit", type=Path, default=PUBLIC_TRACE_AUDIT)
    parser.add_argument("--verify-signatures", action="store_true", help="Verify fixture Ed25519 signatures")
    parser.add_argument("--output", type=Path, help="Write the recalculated calibration report")
    args = parser.parse_args()

    paths = {"checkpoint_trace": args.trace, "action_manifest": args.reference, "public_audit": args.public_audit}
    sources = {key: path.read_bytes() for key, path in paths.items()}
    result = {
        "input_sha256": {key: hashlib.sha256(source).hexdigest() for key, source in sources.items()},
        **evaluate(json.loads(sources["checkpoint_trace"]), sources["action_manifest"],
                   json.loads(sources["public_audit"]), check_signatures=args.verify_signatures),
    }
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
