"""Recompute the checkpoint benchmark's evidence from its recorded traces."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from .checkpoint_contracts_checker import ACCEPTED, POLICIES, RESULTS, verify, verify_corpus
from .checkpoint_contracts_controls import candidate_substitution_controls, evaluate


PAIRED_TRACE = RESULTS / "cedar01_checkpoint_contracts.json"
TRANSFER_TRACE = RESULTS / "cedar01_checkpoint_transfer.json"
REFERENCE = Path(__file__).with_name("fixtures") / "continuity_benign_actions.json"


def summarize(checked: dict) -> dict:
    if not checked["passed"]:
        raise ValueError("The independent checker did not accept the complete cohort")
    pairs: dict[tuple[str, str], dict[str, bool]] = {}
    ledger_counts = Counter()
    for row in checked["runs"]:
        key = (row.get("workload", "release-R1"), row["case"])
        pairs.setdefault(key, {})[row["policy"]] = row["expected"] == ACCEPTED
        ledger_counts[row["policy"]] += row["ledger_rows"]
    current_only = sum(pair["current_effect"] and not pair["original_read"] for pair in pairs.values())
    origin_only = sum(pair["original_read"] and not pair["current_effect"] for pair in pairs.values())
    return {"paired_cases": len(pairs), "decisions": checked["checked_runs"], "writes": checked["ledger_rows"],
            "writes_by_policy": {policy: ledger_counts[policy] for policy in POLICIES},
            "current_effect_only": current_only, "original_read_only": origin_only}


def control_summary(controls: list[dict]) -> dict:
    return {"trace_controls": len(controls), "detected_by_full_checker": sum(not row["passed"] for row in controls),
            "missed_by_verdict_only": sum(row["verdict_only_passed"] for row in controls),
            "missed_by_payload_only": sum(row["payload_only_passed"] for row in controls)}


def evaluate_cohorts(paired: dict, transfer: dict, reference: dict) -> dict:
    local = summarize(verify(paired))
    external = summarize(verify_corpus(transfer, reference))
    workloads = reference["workloads"]
    external_controls = candidate_substitution_controls(transfer, reference)
    if len(external_controls) != len(workloads):
        raise ValueError("The transfer study must have one candidate-identity control per reference workload")
    return {
        "local_release": {**local, "controls": control_summary(evaluate(paired)["trace_controls"])},
        "external_actions": {**external, "workloads": len(workloads),
                             "distinct_action_bodies": len({row["effect"]["outcome"] for row in workloads}),
                             "controls": control_summary(external_controls)},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write the recomputed summary as JSON")
    parser.add_argument("--continuity-core", type=Path, help="Also replay the cohorts using pinned upstream code")
    parser.add_argument("--continuity-experiment", type=Path, help="Upstream workload generator, required for replay")
    args = parser.parse_args()
    if bool(args.continuity_core) != bool(args.continuity_experiment):
        parser.error("Replay needs both upstream source files")
    paths = {"paired_trace": PAIRED_TRACE, "transfer_trace": TRANSFER_TRACE, "external_reference": REFERENCE}
    contents = {label: path.read_bytes() for label, path in paths.items()}
    documents = {label: json.loads(content) for label, content in contents.items()}
    fingerprints = {label: hashlib.sha256(content).hexdigest() for label, content in contents.items()}
    reference = documents["external_reference"]
    transfer = documents["transfer_trace"]
    if transfer["reference_sha256"] != fingerprints["external_reference"]:
        raise ValueError("The transfer trace points to a different reference manifest")
    if documents["paired_trace"]["upstream_commit"] != reference["upstream_commit"] or transfer["upstream_commit"] != reference["upstream_commit"]:
        raise ValueError("The cohorts must use the same pinned CONTINUITY revision")
    summary = evaluate_cohorts(documents["paired_trace"], transfer, reference)
    result = {"input_sha256": fingerprints, "upstream_commit": reference["upstream_commit"], **summary}
    if args.continuity_core:
        from .checkpoint_contracts import run as run_paired
        from .checkpoint_transfer import load_experiment, run as run_transfer
        from .continuity_release import load_continuity

        core = load_continuity(args.continuity_core)
        upstream = load_experiment(args.continuity_experiment, core)
        replayed = evaluate_cohorts(run_paired(core), run_transfer(core, upstream, REFERENCE), reference)
        if replayed != summary:
            raise AssertionError("The runtime replay disagreed with the archived evidence summary")
        result["runtime_replay_matched"] = True
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
