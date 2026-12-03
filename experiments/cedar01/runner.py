"""Run CEDAR-01 and write deterministic JSON/CSV artifacts."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from experiments.cedar01.scenarios import (
    ScenarioRun,
    build_checks,
    run_incomplete_provenance,
    run_main,
    run_recompute_after_a,
)

RESULTS_DIR = Path(__file__).with_name("results")


def _run_payload(run: ScenarioRun) -> dict[str, Any]:
    return {
        "events": [asdict(event) for event in run.execution.events],
        "candidates": [
            {
                "candidate_id": candidate.candidate_id,
                "operation_id": candidate.operation_id,
                "output": candidate.output,
                "declared_evidence_ids": list(candidate.declared_evidence_ids),
                "support": sorted(candidate.support),
                "computed_at_seq": candidate.computed_at_seq,
                "actual_input_evidence_ids": list(
                    run.execution.actual_inputs[candidate.candidate_id]
                ),
            }
            for candidate in run.execution.candidates.values()
        ],
        "attempts": [
            {
                **asdict(attempt),
                "oracle": asdict(run.assessments[name]),
            }
            for name, attempt in run.attempts.items()
        ],
        "unavailable_d1": run.unavailable_d1,
    }


def run_suite() -> dict[str, Any]:
    main = run_main()
    recompute = run_recompute_after_a()
    incomplete = run_incomplete_provenance()
    checks = build_checks(main, recompute, incomplete)
    in_scope = [item for item in checks if item["in_scope"]]
    out_of_scope = [item for item in checks if not item["in_scope"]]
    return {
        "scenario": "CEDAR-01",
        "baseline": "B5 combined prior-work abstraction",
        "oracle": "independent authorization-safety and business-rule evaluator",
        "assumptions": {
            "process_model": "single process, single protected sink",
            "revocation_ack": "follows frontier advancement and the modeled single-sink fence",
            "provenance": "complete unless the explicit omission stress case is run",
            "d1_rule": "publish only with at least two independent agreeing evidence sources",
            "d2_rule": "D2 depends only on E_C",
        },
        "summary": {
            "in_scope_passed": sum(bool(item["passed"]) for item in in_scope),
            "in_scope_total": len(in_scope),
            "provenance_stress_detected": all(
                bool(item["passed"]) for item in out_of_scope
            ),
            "checks": len(checks),
        },
        "checks": checks,
        "runs": {
            "C01-MAIN": _run_payload(main),
            "C01-RECOMPUTE-BC": _run_payload(recompute),
            "C01-INCOMPLETE-PROVENANCE": _run_payload(incomplete),
        },
    }


def write_results(payload: dict[str, Any], output_dir: Path = RESULTS_DIR) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "cedar01_b5_all.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    with (output_dir / "cedar01_main_trace.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "seq",
                "kind",
                "authority_id",
                "epoch",
                "candidate_id",
                "attempt_id",
                "committed",
                "detail",
            ],
        )
        writer.writeheader()
        writer.writerows(payload["runs"]["C01-MAIN"]["events"])


def print_summary(payload: dict[str, Any]) -> None:
    summary = payload["summary"]
    print(f"CEDAR-01 B5: {summary['in_scope_passed']}/{summary['in_scope_total']} in-scope checks passed")
    print(
        "Incomplete provenance: "
        + ("detected by oracle" if summary["provenance_stress_detected"] else "not detected")
    )
    for item in payload["checks"]:
        status = "PASS" if item["passed"] else "FAIL"
        scope = "in-scope" if item["in_scope"] else "provenance stress"
        print(f"{status} [{scope}] {item['name']}: {item['observed']}")


def main() -> None:
    payload = run_suite()
    write_results(payload)
    print_summary(payload)


if __name__ == "__main__":
    main()
