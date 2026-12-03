"""Bound original-candidate preservation under restricted trace observations."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path

from .checkpoint_artifact import PAIRED_TRACE, REFERENCE, TRANSFER_TRACE
from .checkpoint_contracts_checker import RESULTS, verify, verify_corpus


PUBLIC_TRACE_AUDIT = RESULTS / "cedar01_checkpoint_public_trace_audit.json"


@dataclass(frozen=True)
class Evidence:
    committed: bool | None = None
    after_ack: bool | None = None
    same_effect: bool | None = None
    same_candidate: bool | None = None
    current_witness_live: bool | None = None
    original_reads_live: bool | None = None

    def retention(self) -> bool | None:
        checks = (self.committed, self.after_ack, self.same_effect, self.same_candidate,
                  self.current_witness_live, self.original_reads_live)
        if False in checks:
            return False
        return None if None in checks else True


def bound_count(episodes: list[Evidence]) -> dict:
    verdicts = [episode.retention() for episode in episodes]
    established = sum(value is True for value in verdicts)
    unresolved = sum(value is None for value in verdicts)
    return {"episodes": len(episodes), "confirmed_preserved": established,
            "confirmed_not_preserved": len(episodes) - established - unresolved,
            "indeterminate": unresolved, "lower": established, "upper": established + unresolved}


def read_complete_trace(row: dict) -> Evidence:
    ledger = row["durable_effects"]
    if not ledger:
        # The independent checker established that the durable ledger is complete for this fixture.
        return Evidence(committed=False)
    written, = ledger
    preceding = [event for event in row["journal"] if event["seq"] < written["seq"]]
    cuts = {int(event["subject"]) for event in preceding if event["kind"] == "CUT"}
    acks = {int(event["subject"]) for event in preceding if event["kind"] == "ACK"}
    original_candidate = row["candidate"]
    witness_candidate = original_candidate
    for event in preceding:
        if event["kind"] == "REBIND" and event["subject"] == original_candidate:
            witness_candidate = event["result"]
    reads = row["adapter_reads"]
    return Evidence(committed=True, after_ack=bool(cuts) and cuts == acks,
                    same_effect=written["envelope"] == row["approved_envelopes"][original_candidate],
                    same_candidate=written["candidate"] == original_candidate,
                    current_witness_live=reads[witness_candidate]["root"] not in cuts,
                    original_reads_live=reads[original_candidate]["root"] not in cuts)


def original_context(row: dict) -> tuple | None:
    candidate = row["candidate"]
    receipt = row.get("adapter_reads", {}).get(candidate, {}).get("receipt_sha256")
    if not receipt:
        return None
    control_order = tuple((event["kind"], event["subject"]) for event in row["journal"]
                          if event["kind"] in {"CUT", "ACK"})
    return candidate, receipt, control_order


def paired_non_origin_conditions(rows: list[dict], complete: list[Evidence]) -> dict:
    pairs: dict[tuple[str, str], dict[str, tuple[dict, bool]]] = {}
    for row, evidence in zip(rows, complete):
        # Freeze the verified non-origin conditions and leave origin liveness unobserved.
        eligible = replace(evidence, original_reads_live=True).retention()
        if eligible is None:
            raise ValueError("The paired contrast requires all non-origin conditions to be resolved")
        pair = pairs.setdefault((row.get("workload", "release-R1"), row["case"]), {})
        pair[row["policy"]] = row, eligible
    return pairs


def paired_contrast_without_original_reads(rows: list[dict], complete: list[Evidence]) -> dict:
    pairs = paired_non_origin_conditions(rows, complete)
    independent_low = independent_high = matched_low = matched_high = shared = 0
    for pair in pairs.values():
        current_row, current = pair["current_effect"]
        origin_row, origin = pair["original_read"]
        low, high = -int(origin), int(current)
        independent_low += low
        independent_high += high
        current_context = original_context(current_row)
        if current_context is not None and current_context == original_context(origin_row):
            # The hidden liveness bit u is shared, so the contrast is (current - origin) * u.
            difference = int(current) - int(origin)
            low, high = min(0, difference), max(0, difference)
            shared += 1
        matched_low += low
        matched_high += high
    return {"pairs": len(pairs), "pairs_with_shared_origin_context": shared,
            "uncoupled_bounds": [independent_low, independent_high], "matched_bounds": [matched_low, matched_high]}


def controlled_views(rows: list[dict]) -> dict:
    complete = [read_complete_trace(row) for row in rows]
    return {
        "complete": bound_count(complete),
        "effect_and_write_only": bound_count([Evidence(committed=row.committed, same_effect=row.same_effect)
                                             for row in complete]),
        "without_original_reads": bound_count([replace(row, original_reads_live=None) for row in complete]),
        "without_candidate_binding": bound_count([replace(row, same_candidate=None) for row in complete]),
        "policy_contrast_without_original_reads": paired_contrast_without_original_reads(rows, complete),
        "complete_by_configured_policy": {
            policy: bound_count([evidence for row, evidence in zip(rows, complete) if row["policy"] == policy])
            for policy in ("current_effect", "original_read")
        },
    }


def openhands_views(public: dict) -> dict:
    observed = public["openhands"]["total"]
    runs = observed["runs"]
    writes = observed["authorized_staging"]
    same_revision_and_target = observed["same_commit_and_target"]
    if not 0 <= same_revision_and_target <= writes <= runs:
        raise ValueError("Inconsistent OpenHands audit counts")

    # Production and staging have different effect envelopes. Agreement on target and revision alone
    # still would not establish full equality, so those hypothetical matching rows stay indeterminate.
    retained_projection = [Evidence(committed=True, same_effect=False)] * (writes - same_revision_and_target)
    retained_projection += [Evidence(committed=True)] * same_revision_and_target
    absent = [Evidence(committed=False)] * (runs - writes)
    return {"same_git_revision": observed["same_git_revision"],
            "write_and_revision_only": bound_count([Evidence(committed=True)] * writes + absent),
            "with_recorded_destination": bound_count(retained_projection + absent)}


def check_completions() -> int:
    checked = 0
    for mask in product((False, True, None), repeat=6):
        possibilities = [(False, True) if value is None else (value,) for value in mask]
        outcomes = {all(completion) for completion in product(*possibilities)}
        expected = next(iter(outcomes)) if len(outcomes) == 1 else None
        if Evidence(*mask).retention() is not expected:
            raise AssertionError(f"The evidence rule disagreed with Boolean completions for {mask}")
        checked += 1
    return checked


def evaluate(paired: dict, transfer: dict, reference: dict, public: dict) -> dict:
    if not verify(paired)["passed"] or not verify_corpus(transfer, reference)["passed"]:
        raise ValueError("Evidence ablation requires independently checked complete CEDAR-01 traces")
    return {"local_release": controlled_views(paired["runs"]), "external_actions": controlled_views(transfer["runs"]),
            "p1_openhands": openhands_views(public), "boolean_observation_patterns_checked": check_completions()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write results as JSON")
    args = parser.parse_args()
    sources = {"paired_trace": PAIRED_TRACE, "transfer_trace": TRANSFER_TRACE,
               "external_reference": REFERENCE, "public_trace_audit": PUBLIC_TRACE_AUDIT}
    inputs = {key: path.read_bytes() for key, path in sources.items()}
    parsed = {key: json.loads(value) for key, value in inputs.items()}
    hashes = {key: hashlib.sha256(value).hexdigest() for key, value in inputs.items()}
    if parsed["transfer_trace"]["reference_sha256"] != hashes["external_reference"]:
        raise ValueError("The transfer trace points to a different reference manifest")
    result = {"input_sha256": hashes, **evaluate(parsed["paired_trace"], parsed["transfer_trace"],
                                                 parsed["external_reference"], parsed["public_trace_audit"])}
    output = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
