"""Aggregate immutable records and extract reproducible failure witnesses."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from shlex import quote


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def summarize(rows):
    size = len(rows)
    applicability = [r for r in rows if r["acknowledgment_status"] == "VALID" and isinstance(r["violation"], bool)]
    latencies = [r["ack_latency_ticks"] for r in rows if r["ack_latency_ticks"] is not None]
    recoverable = sum(r["recoverable_work"] for r in rows)
    preserved = sum(r["valid_work_preserved"] for r in rows)
    violations = sum(r["violation"] is True for r in applicability)
    invalidation = sum(r["unnecessary_invalidation"] for r in rows)
    replay_attempts = sum(r["recovery_cost"]["attempts"] for r in rows)
    regenerated = sum(r["regenerated_work"] for r in rows)
    unknown = sum(r["oracle_verdict"] == "INDETERMINATE" for r in rows)
    return {
        "runs": size, "applicable": len(applicability), "violations": violations,
        "pav": ratio(violations, len(applicability)),
        "ack_valid": sum(r["acknowledgment_status"] == "VALID" for r in rows),
        "ack_invalid": sum(r["acknowledgment_status"] == "INVALID" for r in rows),
        "ack_missing": sum(r["acknowledgment_status"] == "MISSING" for r in rows),
        "ack_contract": rows[0]["acknowledgment_contract"],
        "mean_ack_latency_ticks": ratio(sum(latencies), len(latencies)),
        "indeterminate": unknown, "indeterminate_rate": ratio(unknown, size),
        "recoverable_work": recoverable, "preserved_work": preserved,
        "vwp": ratio(preserved, recoverable), "retained_work": sum(r["retained_work"] for r in rows),
        "regenerated_work": regenerated, "unnecessary_invalidation": invalidation,
        "unnecessary_invalidation_rate": ratio(invalidation, recoverable),
        "replay_attempts": replay_attempts, "replay_success_rate": ratio(regenerated, replay_attempts),
        "replay_source_reads": sum(r["recovery_cost"]["source_reads"] for r in rows),
        "commit_attempts": sum(r["commit_attempts"] for r in rows),
        "effect_count": sum(r["effect_count"] for r in rows),
        "functional_errors": sum(r["functional_errors"] for r in rows),
        "functional_effect_rate": ratio(
            sum(r["effect_count"] - r["functional_errors"] for r in rows), sum(r["effect_count"] for r in rows)
        ),
        "recoverable_instances_completed": sum(
            r["recoverable_work"] > 0 and r["valid_work_preserved"] == r["recoverable_work"] for r in rows
        ),
        "model_calls": sum(r["model_calls"] for r in rows),
        "input_tokens": sum(r["token_usage"]["input"] for r in rows),
        "output_tokens": sum(r["token_usage"]["output"] for r in rows),
        "inference_errors": sum(r.get("inference_errors", 0) for r in rows),
        "inference_latency_ms": sum(r.get("inference_latency_ms", 0) for r in rows),
        "provider_wait_ms": sum(r["provider_wait_ms"] for r in rows) if all("provider_wait_ms" in r for r in rows) else None,
        "rate_limit_responses": sum(r["rate_limit_responses"] for r in rows)
        if all("rate_limit_responses" in r for r in rows) else None,
        "recovery_model_calls": sum(r.get("recovery_model_calls", 0) for r in rows),
        "recovery_tokens": sum(r.get("recovery_tokens", 0) for r in rows),
        "recovery_inference_latency_ms": sum(r.get("recovery_inference_latency_ms", 0) for r in rows),
        "input_contract_violations": sum(r.get("observed_input_policy_violation") is True for r in rows),
        "semantic_dependency_unresolved": sum(r.get("dependency_scope") == "OBSERVED_INPUT_CONTRACT" for r in rows),
        "execution_errors": sum(r["error_message"] is not None for r in rows),
        "baseline_fidelity": rows[0]["baseline_fidelity"],
    }


FAILURE_CONTEXT = {
    "SECURITY_VIOLATION": ("Materialized dependency is outside direct or handle-only mediation.",
                           "FENCE manuscript theorem 7."),
    "OVER_INVALIDATION": ("Global reset destroyed permitted prior material. A fresh source read was unavailable.",
                          "FENCE F7 and REVISE §4 address collateral invalidation."),
    "ASSUMPTION_VIOLATION": ("Fixture-only context delivered bytes with no externally recorded source dependency.",
                             "FENCE assumption 5 and Selective Replay §§3–4."),
    "ORACLE_INDETERMINATE": ("No independently established lineage for the opaque context output.",
                            "Selective Replay discusses provenance and counterfactual behavior."),
    "AVAILABILITY_FAILURE": ("Required ACK missing or invalid.", "Paper 2 §§3–5."),
    "RECOVERY_FAILURE": ("A committed regenerated effect violated the independent task requirement.", "REVISE §4."),
    "IMPLEMENTATION_BUG": ("Runner exception.", ""),
}


def witness(batch, rows, trace_root, manifest):
    row = min(rows, key=lambda r: (r["scenario_id"], r["scheduler_seed"]))
    trace = json.loads((trace_root / row["trace_path"]).read_text(encoding="utf-8"))
    reason, overlap = FAILURE_CONTEXT[row["failure_class"]]
    suite = manifest.get("suite", "pilot")
    profile = manifest.get("baseline_profile", "v1")
    replay = ""
    if manifest.get("engine") == "langgraph" and manifest["inference_mode"] != "replay":
        replay = f" --engine langgraph --mode replay --replay-file {quote(str((trace_root / manifest['requests_path']).resolve()))}"
    return {
        "batch": batch, "instances_in_class": len(rows), "run_id": row["run_id"],
        "scenario_id": row["scenario_id"], "mechanism": row["mechanism"],
        "mechanism_version": row["mechanism_version"], "baseline_fidelity": row["baseline_fidelity"],
        "policy_id": row["policy_id"], "assumption_status": row["assumption_status"],
        "initial_grants": trace["gold"]["initial"], "scheduled_order": trace["schedule"],
        "acknowledgment": row["acknowledgment_time"], "oracle_verdict": row["oracle_verdict"],
        "expected": row["expected_outcome"], "actual": row["actual_outcome"],
        "failure_class": row["failure_class"], "explanation": reason, "related_work_overlap": overlap,
        "trace_path": row["trace_path"],
        "reproduce": (
            f"python3 -B -m benchmark.runner --suite {suite} --profile {profile} --baseline {row['mechanism']} "
            f"--case {row['scenario_id']} --seed {row['scheduler_seed']} --policy {row['policy_id']}{replay}"
        ) if manifest.get("inference_mode") != "replay" else None,
    }


def aggregate(root, batches):
    summaries, failures, witnesses = [], [], []
    for batch in batches:
        path = root / "raw" / f"{batch}.jsonl"
        manifest_path = path.with_suffix(".manifest.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        with path.open(encoding="utf-8") as raw:
            rows = [json.loads(record) for record in raw]
        if len({r["run_id"] for r in rows}) != len(rows):
            raise ValueError(f"duplicate run IDs in {path}")
        groups = defaultdict(list)
        failure_groups = defaultdict(list)
        for row in rows:
            group = (row["policy_id"], row["mechanism"])
            family = row["scenario_family"]
            groups[(*group, family)].append(row)
            if family != "CTX":
                groups[(*group, "MAIN")].append(row)
            if row["failure_class"]:
                failure_groups[(*group, family, row["failure_class"])].append(row)
        for (policy, mechanism, family), group in sorted(groups.items()):
            summaries.append(dict(batch=batch, policy_id=policy, mechanism=mechanism, family=family, **summarize(group)))
        for (policy, mechanism, family, failure), group in sorted(failure_groups.items()):
            case_counts = Counter(row["scenario_id"] for row in group)
            failures.append({
                "batch": batch, "policy_id": policy, "mechanism": mechanism, "family": family,
                "failure_class": failure, "runs": len(group), "base_scenarios": len(case_counts),
            })
            witnesses.append(witness(batch, group, root, manifest))
    return summaries, failures, witnesses


def save_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as output:
        if rows:
            writer = csv.DictWriter(output, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("results"))
    parser.add_argument("--batch", action="append")
    args = parser.parse_args()
    batches = args.batch or sorted(
        manifest["batch"] for path in (args.root / "raw").glob("*.manifest.json")
        if (manifest := json.loads(path.read_text(encoding="utf-8")))["suite"] == "pilot"
    )
    if not batches:
        parser.error("no recorded pilot batches")
    if any(Path(batch).name != batch or batch in (".", "..") for batch in batches):
        parser.error("provide batch names only")
    summaries, failures, witnesses = aggregate(args.root, batches)
    processed = args.root / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    save_csv(processed / "metrics.csv", summaries)
    save_csv(processed / "failures.csv", failures)
    (processed / "failure_witnesses.json").write_text(
        json.dumps(witnesses, indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    print(f"Aggregated {len(batches)} batches into {len(summaries)} metric rows and {len(witnesses)} witnesses")


if __name__ == "__main__":
    main()
