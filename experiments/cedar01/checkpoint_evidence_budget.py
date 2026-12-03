"""Measure the lineage lookups needed to resolve a matched policy comparison."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from itertools import combinations, product
from pathlib import Path

from .checkpoint_artifact import PAIRED_TRACE, REFERENCE, TRANSFER_TRACE
from .checkpoint_contracts_checker import verify, verify_corpus
from .checkpoint_evidence_bounds import original_context, paired_non_origin_conditions, read_complete_trace


@dataclass
class AuditInputs:
    weights: list[int]
    hidden: list[bool]
    fixed_contrast: int = 0
    known_retentions: int = 0
    unresolved_retentions: int = 0
    resolved_from_current_witness: int = 0


def current_witness_is_original_receipt(row: dict) -> bool:
    candidate = row["candidate"]
    witness = candidate
    for event in row["journal"]:
        if event["kind"] == "REBIND" and event["subject"] == candidate:
            witness = event["result"]
    reads = row["adapter_reads"]
    return reads[witness]["receipt_sha256"] == reads[candidate]["receipt_sha256"]


def prepare_units(rows: list[dict], *, keep_current_origin_links: bool,
                  share_context_across_schedules: bool = False) -> AuditInputs:
    """Group liveness only where the audit allows reuse of the verified origin context."""
    complete = [read_complete_trace(row) for row in rows]
    evidence_by_run = {(row.get("workload", "release-R1"), row["case"], row["policy"]): evidence
                       for row, evidence in zip(rows, complete)}
    units: dict[tuple, list[tuple[int, int, bool, bool]]] = {}
    for key, pair in paired_non_origin_conditions(rows, complete).items():
        current_row, current = pair["current_effect"]
        origin_row, origin = pair["original_read"]
        if not (current or origin):
            continue
        context = original_context(current_row)
        if context is None or context != original_context(origin_row):
            raise ValueError("This audit requires a verified shared receipt and cut order for every write pair")
        live = {evidence_by_run[(*key, policy)].original_reads_live for policy, (_, eligible) in pair.items() if eligible}
        if len(live) != 1 or None in live:
            raise AssertionError("The complete trace contradicted the shared-origin lookup")
        retention = live.pop()
        weight = int(current) - int(origin)
        candidates = int(current) + int(origin)
        linked = keep_current_origin_links and any(current_witness_is_original_receipt(row)
                                                   for row, eligible in pair.values() if eligible)
        # Reuse requires a common authority namespace for the workload. The default
        # treats each separately provisioned schedule as its own evaluation scope.
        unit = (key[0], context) if share_context_across_schedules else key
        units.setdefault(unit, []).append((weight, candidates, retention, linked))

    inputs = AuditInputs(weights=[], hidden=[])
    for observations in units.values():
        weights, label_counts, retentions, links = zip(*observations)
        weight, candidates = sum(weights), sum(label_counts)
        retention = retentions[0]
        if any(answer != retention for answer in retentions):
            raise ValueError("The complete trace contradicted the shared authority context")
        if any(links):
            if not retention:
                raise AssertionError("A live witness was linked to an original receipt that was not live")
            inputs.known_retentions += candidates
            inputs.fixed_contrast += weight
            inputs.resolved_from_current_witness += 1
        else:
            inputs.weights.append(weight)
            inputs.hidden.append(retention)
            inputs.unresolved_retentions += candidates
    return inputs


def priority(weights: list[int]) -> list[int]:
    return sorted((index for index, weight in enumerate(weights) if weight), key=lambda index: -abs(weights[index]))


def simulate(inputs: AuditInputs) -> dict:
    weights, hidden = inputs.weights, inputs.hidden
    if len(weights) != len(hidden):
        raise ValueError("Each unresolved lookup needs one archive answer")
    total = len(weights)
    pending = priority(weights)
    lower = inputs.fixed_contrast + sum(min(0, weight) for weight in weights)
    upper = inputs.fixed_contrast + sum(max(0, weight) for weight in weights)
    initial_width = upper - lower
    observations = []
    for budget in range(total + 1):
        if 0 < budget <= len(pending):
            index = pending[budget - 1]
            weight = weights[index]
            revealed = weight * int(hidden[index])
            lower += revealed - min(0, weight)
            upper += revealed - max(0, weight)
        # Every unit is equally likely to remain unopened after uniformly ordering the deduplicated units.
        uniform_width = initial_width * (total - budget) / total if total else 0.0
        observations.append({"budget": budget, "lookups_used": min(budget, len(pending)),
                             "contrast_interval": [lower, upper], "width": upper - lower,
                             "uniform_expected_width": uniform_width})
    actual = inputs.fixed_contrast + sum(weight * int(live) for weight, live in zip(weights, hidden))
    if lower != actual or upper != actual:
        raise AssertionError("The selected evidence did not resolve the complete-data contrast")
    return {"lookups_for_all_run_labels": total, "minimum_lookups_for_exact_contrast": len(pending),
            "complete_data_contrast": actual, "nonzero_weights": [weights[index] for index in pending],
            "resolved_from_current_witness": inputs.resolved_from_current_witness,
            "total_retention_before_lookups": [inputs.known_retentions,
                                               inputs.known_retentions + inputs.unresolved_retentions],
            "budget_curve": observations}


def compare_projections(rows: list[dict], *, check_context_reuse: bool = False) -> dict:
    result = {"without_current_origin_links": simulate(prepare_units(rows, keep_current_origin_links=False)),
              "with_current_origin_links": simulate(prepare_units(rows, keep_current_origin_links=True))}
    if check_context_reuse:
        result["with_current_origin_links_and_cross_schedule_reuse"] = simulate(
            prepare_units(rows, keep_current_origin_links=True, share_context_across_schedules=True))
    return result


def check_small_instances() -> int:
    checked = 0
    for values in product(range(-2, 3), repeat=4):
        weights = list(values)
        order = priority(weights)
        for budget in range(len(weights) + 1):
            chosen = set(order[:budget])
            remaining = sum(abs(weight) for index, weight in enumerate(weights) if index not in chosen)
            widths = []
            for subset in combinations(range(len(weights)), budget):
                unopened = [weight for index, weight in enumerate(weights) if index not in subset]
                scores = [sum(weight * bit for weight, bit in zip(unopened, completion))
                          for completion in product((0, 1), repeat=len(unopened))]
                widths.append(max(scores) - min(scores))
            optimal = min(widths)
            if remaining != optimal:
                raise AssertionError(f"The priority rule was suboptimal for {weights} with budget {budget}")
            checked += 1
    return checked


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--independent-witness-trace", type=Path,
                        help="Also recompute the independent witness cohort and context reuse control")
    parser.add_argument("--output", type=Path, help="Write budget curves and source hashes as JSON")
    args = parser.parse_args()
    paths = {"paired_trace": PAIRED_TRACE, "transfer_trace": TRANSFER_TRACE, "external_reference": REFERENCE}
    inputs = {key: path.read_bytes() for key, path in paths.items()}
    parsed = {key: json.loads(source) for key, source in inputs.items()}
    fingerprints = {key: hashlib.sha256(source).hexdigest() for key, source in inputs.items()}
    paired, transfer, reference = (parsed[key] for key in paths)
    if (transfer["reference_sha256"] != fingerprints["external_reference"]
            or not verify(paired)["passed"] or not verify_corpus(transfer, reference)["passed"]):
        raise ValueError("The budget study requires independently checked checkpoint cohorts")
    report = {"input_sha256": fingerprints, "local_release": compare_projections(paired["runs"]),
              "external_actions": compare_projections(transfer["runs"]),
              "exhaustive_budget_comparisons": check_small_instances()}
    if args.independent_witness_trace:
        source = args.independent_witness_trace.read_bytes()
        witness = json.loads(source)
        if (witness["reference_sha256"] != fingerprints["external_reference"]
                or not verify_corpus(witness, reference, independent_witness=True)["passed"]):
            raise ValueError("The independent witness trace did not match the reference and oracle")
        fingerprints["independent_witness_trace"] = hashlib.sha256(source).hexdigest()
        report["independent_witness"] = compare_projections(witness["runs"], check_context_reuse=True)
    output = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
