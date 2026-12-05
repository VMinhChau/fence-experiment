"""Freeze the deterministic Phase 11 matrix and audit recorded coverage."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from benchmark.baselines import ADAPTER_PROFILES, ORIGINAL_PROFILE
from benchmark.followup.coverage import COVERAGE_CASES
from benchmark.followup.expansion_audit import ORIGINAL
from benchmark.followup.phase11_catalog import CONTROL_BASELINES, catalog, register
from benchmark.followup.phase11_qualification import ADDITIONAL_SCHEDULES, PILOT_CASES, context_probes
from benchmark.followup.suite import FIXTURES, SCHEDULES, manifest
from benchmark.policies import POLICIES
from benchmark.runner import json_text
from benchmark.scenarios import INTERLEAVINGS, PLANS


ARCHIVES = (
    (f"{ORIGINAL}/raw/original-v1-p1.jsonl", "all"),
    (f"{ORIGINAL}/raw/original-v1-p2.jsonl", "all"),
    (f"{ORIGINAL}/extension.jsonl", "all"),
    ("phase11-coverage-f5-f7-20261205/extension.jsonl", "all"),
    ("phase11-coverage-wave2-20261205/coverage.jsonl", "all"),
    ("phase11-qualification-20261205/runs.jsonl", "all"),
    ("phase11-catalog-20261205/catalog/runs.jsonl", "fence-only"),
)


def matrix():
    new_cases = tuple(catalog())
    registration = register(new_cases)
    pilot = {seed: {"events": (*events, "commit"), "runner": "serial"}
             for seed, events in enumerate(INTERLEAVINGS)}
    added = {seed: {"events": events, "runner": "followup"} for seed, events in ADDITIONAL_SCHEDULES.items()}
    followup = {seed: {"events": events, "runner": "followup"} for seed, events in enumerate(SCHEDULES)}
    cases = [{"plan": plan, "gold": manifest(plan), "schedules": {**pilot, **added}}
             for plan in PILOT_CASES]
    cases += [{"plan": plan, "gold": manifest(plan), "schedules": followup}
              for plan in (*FIXTURES, *COVERAGE_CASES)]
    cases += [{"plan": plan, "gold": gold, "schedules": followup} for plan, gold in new_cases]
    contexts = [(plan, 3, manifest(plan)) for plan in PLANS if plan.context != "none"]
    contexts += list(context_probes())
    return {"scope": "synthetic-release-ledger", "profile": ORIGINAL_PROFILE, "policies": POLICIES,
            "mechanisms": {name: {"version": cls.version, "fidelity": cls.fidelity, "ack": cls.ack_kind}
                           for name, cls in ADAPTER_PROFILES[ORIGINAL_PROFILE].items()},
            "family_counts": registration["family_totals"], "main_cases": cases,
            "context_cases": [{"plan": plan, "gold": gold, "schedules": {seed: pilot[seed]}}
                              for plan, seed, gold in contexts],
            "source_sha256": registration["source_sha256"]}


def expected_keys(cases, arms):
    return {(row["plan"].scenario, seed, policy, arm) for row in cases
            for seed, policy, arm in product(row["schedules"], POLICIES, arms)}


def comparison_metrics(row):
    recovery = row.get("recovery_cost", {})
    return {
        "ack": row.get("ack", row.get("acknowledgment_status")),
        "post_ack_violation": row.get("post_ack_violation", row.get("violation")),
        "retained": row.get("retained", row.get("retained_work")),
        "regenerated": row.get("regenerated", row.get("regenerated_work")),
        "effects": row.get("effects", row.get("effect_count")),
        "functional_errors": row["functional_errors"],
        "replay_source_reads": row.get("replay_source_reads", recovery.get("source_reads")),
    }


def archived_metrics(results, mechanism):
    indexed = {}
    for relative, _ in ARCHIVES:
        with (results / relative).open(encoding="utf-8") as stream:
            for row in map(json.loads, stream):
                if row["mechanism"] != mechanism or row["scenario_id"].startswith("CTX-"):
                    continue
                key = (row["scenario_id"], row.get("seed", row.get("scheduler_seed")),
                       row.get("policy", row.get("policy_id")))
                if key in indexed or row.get("error_message"):
                    raise ValueError(f"Invalid archived {mechanism} record: {key}")
                indexed[key] = comparison_metrics(row)
    return indexed


def verify_calibration(path, registration, archived, arm):
    evidence = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((path / "registration.json").read_text(encoding="utf-8"))
    is_b7 = arm == "authority-enforcement"
    label = {"chronomem": "B4", "memtxn": "B6", "authority-enforcement": "B7",
             "paper1": "B9", "paper2": "B10", "ietf": "B12"}[arm]
    if (evidence["decision"] != "CALIBRATED_MAIN_PROFILE" or evidence["failed_checks"]
            or manifest["main_cases"] != json.loads(json_text(registration["main_cases"]))):
        raise ValueError(f"{label} calibration does not match the registered main profile")
    expected = expected_keys(registration["main_cases"], (arm,))
    raw = (path / "runs.jsonl").read_bytes()
    seen = set()
    for line in raw.splitlines():
        row = json.loads(line)
        key = (row["scenario_id"], row["seed"], row["policy"], row["mechanism"])
        if (key not in expected or key in seen or row["version"] != manifest["candidate_version"]
                or row["fidelity"] != manifest["candidate_fidelity"] or not row["same_ledger_and_decisions"]
                or row["ack"] != "VALID" or row["functional_errors"]
                or (not is_b7 and not row["persisted_matches_ledger"])):
            raise ValueError(f"Invalid {label} calibration row: {key}")
        if key in archived and (not row["archive_match"] or comparison_metrics(row) != archived[key]):
            raise ValueError(f"{label} calibration differs from the archived comparison: {key}")
        seen.add(key)
    totals = evidence["totals"]
    complete_evidence = (totals["reader_authorized_effects"] == totals["effects"] if is_b7
                         else totals["persisted_matches"] == len(expected))
    if arm == "chronomem":
        controls = evidence["controls"]
        complete_evidence = (complete_evidence and totals["memory_writes"] > 0 and totals["restores"] > 0
                             and len(controls) == 5 and all(row["pass"] for row in controls))
    elif arm == "memtxn":
        complete_evidence = (complete_evidence and totals["memory_writes"] > 0 and totals["recoveries"] > 0
                             and evidence["controls"]["recovery"]["pass"] and evidence["controls"]["contention"]["pass"])
    elif arm == "paper1":
        complete_evidence = complete_evidence and totals["effects"] > 0 and evidence["controls"]["pass"]
    elif arm == "paper2":
        complete_evidence = (complete_evidence and totals["durable_records"] > 0
                             and totals["initial_ack_withheld"] > 0 and evidence["controls"]["pass"])
    if seen != expected or not complete_evidence:
        raise ValueError(f"Incomplete {label} calibration or effect evidence")
    return seen, {"version": manifest["candidate_version"], "fidelity": manifest["candidate_fidelity"],
                  "scope": f"calibrated-local-{label}-main", "rows": len(seen), "sha256": sha256(raw).hexdigest(),
                  "rechecked_archived_rows": len(archived)}


def verify_local_b5(path, registration, archived):
    arm = "dependency-rollback"
    manifest = json.loads((path / "registration.json").read_text(encoding="utf-8"))
    evidence = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    mechanism = registration["mechanisms"][arm]
    cases = registration["main_cases"]
    if (manifest["mode"] != "G2-B5-catalog-applicability" or evidence["failed_checks"]
            or manifest["cases"] != json.loads(json_text(cases))
            or manifest["local_baseline_version"] != mechanism["version"] or manifest["fidelity"] != mechanism["fidelity"]):
        raise ValueError("B5 local evidence does not match the registered main profile")
    expected = expected_keys(cases, (arm,))
    projected = {c["plan"].scenario for c in cases if c["plan"].chain[:-1].count("memory") == 1}
    if projected != set(manifest["projected_cases"]):
        raise ValueError("B5 local evidence has inconsistent planner applicability")
    raw = (path / "local-runs.jsonl").read_bytes()
    seen = set()
    for line in raw.splitlines():
        row = json.loads(line)
        key = (row["scenario_id"], row["seed"], row["policy"], row["mechanism"])
        scope = "explicit_memory" if row["scenario_id"] in projected else "no_explicit_memory"
        if (key not in expected or key in seen or row["scope"] != scope or row["version"] != mechanism["version"]
                or row["fidelity"] != mechanism["fidelity"] or row["ack_contract"] != mechanism["ack"]
                or row["ack"] != "VALID" or row["functional_errors"]):
            raise ValueError(f"Invalid B5 local observation: {key}")
        if key in archived and (not row["archive_match"] or comparison_metrics(row) != archived[key]):
            raise ValueError(f"B5 local observation differs from the archive: {key}")
        seen.add(key)
    if seen != expected:
        raise ValueError("Incomplete B5 local evidence")
    return seen, {**mechanism, "rows": len(seen), "sha256": sha256(raw).hexdigest(),
                  "rechecked_archived_rows": len(archived), "planner_applicable_cases": len(projected)}


def audit(results, registration, *, ifc_catalog=None, controls_dir=None,
          b4_calibration=None, b5_local=None, b6_calibration=None, b7_calibration=None,
          b9_calibration=None, b10_calibration=None, b12_calibration=None):
    main = expected_keys(registration["main_cases"], registration["mechanisms"])
    context = expected_keys(registration["context_cases"], registration["mechanisms"])
    observed = set()
    archives = {}
    pairs = {}
    calibrations = {"chronomem": ("calibrated_b4", b4_calibration),
                    "memtxn": ("calibrated_b6", b6_calibration),
                    "authority-enforcement": ("calibrated_b7", b7_calibration),
                    "paper1": ("calibrated_b9", b9_calibration),
                    "paper2": ("calibrated_b10", b10_calibration),
                    "ietf": ("calibrated_b12", b12_calibration)}
    archived_calibrations = {arm: {} for arm, (_, path) in calibrations.items() if path}
    if b5_local:
        archived_calibrations["dependency-rollback"] = {}
    archive_list = (*ARCHIVES, (ifc_catalog, "ifc-only")) if ifc_catalog else ARCHIVES
    if controls_dir:
        archive_list += tuple((f"{controls_dir}/{name}/runs.jsonl", f"{name}-only") for name in CONTROL_BASELINES)
    for relative, scope in archive_list:
        raw = (results / relative).read_bytes()
        rows = [json.loads(line) for line in raw.splitlines()]
        for row in rows:
            arm = row["mechanism"]
            key = (row["scenario_id"], row.get("seed", row.get("scheduler_seed")),
                   row.get("policy", row.get("policy_id")), arm)
            if key in observed or (key not in main and key not in context):
                raise ValueError(f"Unexpected or duplicate run {key} in {relative}")
            if (scope != "all" and scope != f"{arm}-only") or row.get("error_message"):
                raise ValueError(f"Run does not meet archive scope: {key} in {relative}")
            metadata = {"version": row.get("version", row.get("mechanism_version")),
                        "fidelity": row.get("fidelity", row.get("baseline_fidelity")),
                        "ack": row.get("ack_contract", row.get("acknowledgment_contract"))}
            if metadata != registration["mechanisms"][arm]:
                raise ValueError(f"Archived mechanism metadata differs: {key} in {relative}")
            observed.add(key)
            if ifc_catalog and key in main and arm in ("fence", "ifc"):
                pairs.setdefault(key[:3], {})[arm] = comparison_metrics(row)
            if key in main and arm in archived_calibrations:
                archived_calibrations[arm][key] = comparison_metrics(row)
        archives[relative] = {"scope": scope, "rows": len(rows), "sha256": sha256(raw).hexdigest()}
    evidence_by_calibration = {}
    for arm, (name, path) in calibrations.items():
        if not path:
            continue
        calibrated, evidence = verify_calibration(results / path, registration, archived_calibrations[arm], arm)
        observed.update(calibrated)
        evidence_by_calibration[name] = {"archive": path, **evidence}
    by_pair = Counter(key[:2] for key in main & observed)
    if len(main) != 31200 or len(context) != 780 or context - observed:
        raise ValueError("Unexpected matrix dimensions or missing context controls")
    complete = len(POLICIES) * len(registration["mechanisms"])
    incomplete = main - observed
    summary = {"mode": "preflight-only", "decision": "HOLD", "archives": archives,
               "base_cases": len(registration["main_cases"]), "main_schedules": len(main) // complete,
               "fully_compared_schedules": sum(n == complete for n in by_pair.values()),
               "fence_only_schedules": sum(n == len(POLICIES) for n in by_pair.values()),
               "fully_unobserved_schedules": len(main) // complete - len(by_pair),
               "main_comparison_runs": len(main), "observed_main_runs": len(main & observed),
               "remaining_main_runs": len(incomplete),
               "remaining_by_mechanism": Counter(key[-1] for key in incomplete),
               "context_schedules": len(context) // complete, "observed_context_runs": len(context & observed)}
    if ifc_catalog:
        if len(pairs) != len(main) // len(registration["mechanisms"]) or any(len(arms) != 2 for arms in pairs.values()):
            raise ValueError("The FENCE–IFC archive does not cover the complete paired cohort")
        differences = Counter()
        matching = 0
        for arms in pairs.values():
            differences.update(field for field, value in arms["fence"].items() if value != arms["ifc"][field])
            matching += arms["fence"] == arms["ifc"]
        summary["fence_ifc_only_schedules"] = sum(n == 2 * len(POLICIES) for n in by_pair.values())
        summary["fence_ifc_comparison"] = {"pairs": len(pairs), "matching_pairs": matching,
                                          "metrics": list(next(iter(pairs.values()))["fence"]),
                                          "differences_by_metric": differences}
    if controls_dir:
        local_arms = ("fence", "ifc", *CONTROL_BASELINES) if ifc_catalog else ("fence", *CONTROL_BASELINES)
        local_runs = expected_keys(registration["main_cases"], local_arms)
        if local_runs - observed:
            raise ValueError("The locally reproduced mechanisms do not cover the complete cohort")
        summary["locally_reproduced"] = {"mechanisms": local_arms, "runs": len(local_runs),
                                        "schedules": len(local_runs) // (len(local_arms) * len(POLICIES))}
    summary.update(evidence_by_calibration)
    if b5_local:
        local, attestation = verify_local_b5(results / b5_local, registration, archived_calibrations["dependency-rollback"])
        local_observed = main & (observed | local)
        summary["local_matrix_with_original_b5"] = {
            "b5_archive": b5_local, "b5_evidence": attestation, "observed_main_runs": len(local_observed),
            "remaining_main_runs": len(main - local_observed), "main_comparison_runs": len(main),
        }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ifc-catalog", help="supplemental IFC runs.jsonl path relative to --results")
    parser.add_argument("--controls-dir", help="directory of supplemental B1/B2/B3/B8 outputs relative to --results")
    parser.add_argument("--b4-calibration", help="qualified local B4 directory relative to --results")
    parser.add_argument("--b5-local", help="original local B5 observations directory relative to --results")
    parser.add_argument("--b6-calibration", help="qualified local B6 directory relative to --results")
    parser.add_argument("--b7-calibration", help="qualified local B7 directory relative to --results")
    parser.add_argument("--b9-calibration", help="qualified local B9 directory relative to --results")
    parser.add_argument("--b10-calibration", help="qualified local B10 directory relative to --results")
    parser.add_argument("--b12-calibration", help="qualified local B12 directory relative to --results")
    args = parser.parse_args()
    registration = matrix()
    summary = audit(args.results, registration, ifc_catalog=args.ifc_catalog, controls_dir=args.controls_dir,
                    b4_calibration=args.b4_calibration, b5_local=args.b5_local, b6_calibration=args.b6_calibration,
                    b7_calibration=args.b7_calibration, b9_calibration=args.b9_calibration,
                    b10_calibration=args.b10_calibration, b12_calibration=args.b12_calibration)
    for name in ("calibrated_b4", "calibrated_b6", "calibrated_b7", "calibrated_b9", "calibrated_b10", "calibrated_b12",
                 "local_matrix_with_original_b5"):
        if name in summary:
            registration[name] = summary[name]
    args.output.mkdir(parents=True, exist_ok=False)
    for name, data in (("matrix.json", registration), ("summary.json", summary)):
        (args.output / name).write_text(json_text(data, pretty=True) + "\n", encoding="utf-8")
    print(f"Preflight: {summary['base_cases']} cases, {summary['main_schedules']} schedules, "
          f"{summary['remaining_main_runs']} unexecuted comparison runs")
    local = summary.get("local_matrix_with_original_b5")
    if local:
        print(f"Local matrix with original B5: {local['observed_main_runs']}/{local['main_comparison_runs']} observed; "
              f"main profile decision {summary['decision']}")


if __name__ == "__main__":
    main()
