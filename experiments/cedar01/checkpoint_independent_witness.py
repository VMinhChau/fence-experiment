"""Replay paired checkpoint policies with a newly read, independent commit witness."""

from __future__ import annotations

import argparse
import json
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

from .checkpoint_contracts import POLICIES, Schedule, paired_metrics, run_case
from .checkpoint_contracts_checker import RESULTS, verify_corpus
from .checkpoint_evidence_bounds import bound_count, read_complete_trace
from .checkpoint_evidence_budget import compare_projections
from .checkpoint_transfer import DEFAULT_REFERENCE, EXPERIMENT_SHA256, TransferSink, load_experiment, reference_workloads
from .continuity_release import UPSTREAM_COMMIT, load_continuity
from .receipt_benchmark import digest


SCHEDULES = {
    "a_with_current_c": Schedule("old-a", "witness-c", new_witness_root=2),
    "b_with_current_c": Schedule("old-b", "witness-c", new_witness_root=2),
    "c_retired_after_rebind": Schedule("old-b", "witness-c", retire_after_rebind=2, new_witness_root=2),
    "b_with_own_witness": Schedule("old-b", "old-b"),
}
DEFAULT_OUTPUT = RESULTS / "cedar01_checkpoint_independent_witness.json"


def run(core: ModuleType, experiment: ModuleType, reference_path: Path) -> dict:
    workloads = reference_workloads(core, experiment)
    source = reference_path.read_bytes()
    reference = json.loads(source)
    expected = {"upstream_commit": UPSTREAM_COMMIT, "experiment_sha256": EXPERIMENT_SHA256,
                "workloads": [workload.reference() for workload in workloads]}
    if reference != expected:
        raise ValueError("The native actions differ from the frozen reference manifest")

    rows = []
    with TemporaryDirectory(prefix="cedar01-independent-witness-") as directory:
        for workload in workloads:
            for case, schedule in SCHEDULES.items():
                for policy in POLICIES:
                    path = Path(directory) / f"run-{len(rows)}.sqlite"
                    sink = TransferSink(path, core, experiment, workload, policy)
                    row = run_case(sink, case, workload.effect, schedule=schedule)
                    rows.append({"workload": workload.scenario.scenario_id, **row})

    checked = verify_corpus({"runs": rows}, reference, independent_witness=True)
    if not checked["passed"]:
        raise AssertionError(f"Offline oracle disagreed: {[row for row in checked['runs'] if not row['passed']]}")
    archive_retention = bound_count([read_complete_trace(row) for row in rows])
    if archive_retention["indeterminate"]:
        raise AssertionError("The full archive must resolve all run labels")
    return {"upstream_commit": UPSTREAM_COMMIT, "langgraph": version("langgraph"),
            "reference_sha256": digest(source), "workloads": len(workloads),
            "distinct_action_bodies": len({workload.effect.outcome for workload in workloads}),
            "checked_runs": checked["checked_runs"], "durable_effects": checked["ledger_rows"],
            "post_ack_witness_reads": sum(row["recovery_source_reads"] for row in rows),
            "archive_retention": archive_retention, "archive_additional_lookups": 0,
            "budget": compare_projections(rows, check_context_reuse=True), **paired_metrics(rows), "runs": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--continuity-core", required=True, type=Path)
    parser.add_argument("--continuity-experiment", required=True, type=Path)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE, type=Path)
    parser.add_argument("--output", default=DEFAULT_OUTPUT, type=Path)
    args = parser.parse_args()
    core = load_continuity(args.continuity_core)
    result = run(core, load_experiment(args.continuity_experiment, core), args.reference)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Checked {result['checked_runs']} runs, {result['durable_effects']} writes, "
          f"{result['post_ack_witness_reads']} post-ACK witness reads")
    budget = result["budget"]["with_current_origin_links"]
    print(f"With current-to-origin links: {budget['minimum_lookups_for_exact_contrast']} contrast lookups, "
          f"{budget['lookups_for_all_run_labels']} individual-label lookups")
    shared = result["budget"]["with_current_origin_links_and_cross_schedule_reuse"]
    print(f"With cross-schedule reuse: {shared['minimum_lookups_for_exact_contrast']} contrast lookups, "
          f"{shared['lookups_for_all_run_labels']} individual-label lookups")
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
