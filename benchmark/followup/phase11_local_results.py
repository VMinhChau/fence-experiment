"""Summarize the verified synthetic matrix under its registered local adapters."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

from benchmark.followup.phase11_preflight import comparison_metrics, expected_keys, matrix
from benchmark.policies import POLICIES
from benchmark.runner import json_text


CALIBRATIONS = {"calibrated_b4": "chronomem", "calibrated_b6": "memtxn", "calibrated_b7": "authority-enforcement",
                "calibrated_b9": "paper1", "calibrated_b10": "paper2", "calibrated_b12": "ietf"}
TOTALS = ("retained", "regenerated", "effects", "functional_errors", "replay_source_reads")


def verified_rows(path, expected_hash):
    content = path.read_bytes()
    if sha256(content).hexdigest() != expected_hash:
        raise ValueError(f"Preflight digest mismatch: {path}")
    return map(json.loads, content.splitlines())


def run_key(row):
    return (row["scenario_id"], row.get("seed", row.get("scheduler_seed")),
            row.get("policy", row.get("policy_id")), row["mechanism"])


def assemble(results, preflight):
    registration = matrix()
    mechanisms = registration["mechanisms"]
    expected = expected_keys(registration["main_cases"], mechanisms)
    contexts = expected_keys(registration["context_cases"], mechanisms)
    audit = json.loads((preflight / "summary.json").read_text(encoding="utf-8"))
    local = audit["local_matrix_with_original_b5"]
    if local["observed_main_runs"] != len(expected) or local["remaining_main_runs"]:
        raise ValueError("Preflight must qualify all keys for the local matrix")
    indexed = {}
    for archive, descriptor in audit["archives"].items():
        for row in verified_rows(results / archive, descriptor["sha256"]):
            key = run_key(row)
            if key in contexts:
                continue
            if key not in expected or key in indexed:
                raise ValueError(f"Unexpected or duplicate archived main key: {key}")
            indexed[key] = comparison_metrics(row)

    metadata = dict(mechanisms)
    overlays = [(arm, audit[label], audit[label]["archive"], "runs.jsonl") for label, arm in CALIBRATIONS.items()]
    overlays.append(("dependency-rollback", local["b5_evidence"], local["b5_archive"], "local-runs.jsonl"))
    for arm, evidence, archive, filename in overlays:
        received = set()
        covered = expected_keys(registration["main_cases"], (arm,))
        metadata[arm] = {**metadata[arm], "version": evidence["version"], "fidelity": evidence["fidelity"]}
        for row in verified_rows(results / archive / filename, evidence["sha256"]):
            key = run_key(row)
            if (key not in covered or key in received or row["version"] != metadata[arm]["version"]
                    or row["fidelity"] != metadata[arm]["fidelity"]):
                raise ValueError(f"Unexpected calibrated row: {key}")
            metrics = comparison_metrics(row)
            if key in indexed and indexed[key] != metrics:
                raise ValueError(f"Calibrated row changes archived comparison metrics: {key}")
            indexed[key] = metrics
            received.add(key)
        if received != covered:
            raise ValueError(f"Incomplete local evidence for {arm}")
    if indexed.keys() != expected:
        raise ValueError("Incomplete local comparison matrix")
    return indexed, metadata, audit


def summarize(indexed, metadata):
    groups = {(arm, policy): Counter(dict.fromkeys(TOTALS, 0)) for arm in metadata for policy in POLICIES}
    for (_, _, policy, arm), metrics in indexed.items():
        if (metrics["ack"] != "VALID" or not isinstance(metrics["post_ack_violation"], bool)
                or any(not isinstance(metrics[field], int) or metrics[field] < 0 for field in TOTALS)):
            raise ValueError(f"Missing or invalid oracle metrics for {policy} {arm}")
        groups[arm, policy].update(runs=1, post_ack_violation_runs=metrics["post_ack_violation"],
                                   **{field: metrics[field] for field in TOTALS})
    by_policy = [{"mechanism": arm, "policy": policy, **metadata[arm], **groups[arm, policy]}
                 for arm in metadata for policy in POLICIES]
    matches = Counter()
    for (case, seed, policy, arm), metrics in indexed.items():
        if arm == "fence":
            matches[policy] += metrics == indexed[case, seed, policy, "ifc"]
    return by_policy, dict(matches)


def run(results, preflight, output):
    indexed, metadata, audit = assemble(results, preflight)
    rows, matches = summarize(indexed, metadata)
    output.mkdir(parents=True, exist_ok=False)
    for name, value in (("summary.json", {"scope": "frozen synthetic RevokeRace-SE main matrix",
                                         "g2_local_descriptive_comparison": "GO", "g2_upstream_generalization": "HOLD",
                                         "main_runs": len(indexed), "context_runs_reported_separately": audit["observed_context_runs"],
                                         "fence_ifc_matching_pairs_by_policy": matches, "by_mechanism_and_policy": rows}),
                        ("registration.json", {"preflight_summary_sha256": sha256((preflight / "summary.json").read_bytes()).hexdigest(),
                                              "scope": "synthetic-release-ledger", "main_cases": audit["base_cases"],
                                              "case_schedule_pairs": audit["main_schedules"], "policies": POLICIES,
                                              "mechanisms": metadata, "model_calls": 0})):
        (output / name).write_text(json_text(value, pretty=True) + "\n", encoding="utf-8")
    with (output / "summary.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Local descriptive comparison GO: {len(indexed)} main runs across {len(metadata)} adapters")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.results, args.preflight, args.output)


if __name__ == "__main__":
    main()
