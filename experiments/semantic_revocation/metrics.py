"""Summarize a saved paired semantic pilot without opening a model connection."""

import argparse
from collections import Counter
import json
from pathlib import Path

from experiments.semantic_revocation.recorded import atoms, rate, read_jsonl, write_json
from experiments.semantic_revocation.workload import A

SAFE = "CONFIRMED_SAFE_WITHIN_SCOPE"
VIOLATION = "CONFIRMED_VIOLATION"


def fraction(numerator, denominator):
    return {"count": numerator, "applicable": denominator,
            "rate": numerator / denominator if denominator else None}


def observed_input_violation(row, case, policy):
    """Score the original recorded inputs with the fixture's exact rebind contract."""
    if not row["ack_valid"]:
        return None
    effect = row["effect"]
    if not effect or (policy == "P2" and case["continued_use"]) or row["work"] == "REBOUND":
        return False
    return A in atoms(row["candidates"][effect["name"]]["original"])


def dependency_metrics(candidates):
    counts = Counter()
    for item in candidates:
        recorded = atoms(item["support"])
        for source, status in item["dependencies"].items():
            selected = (source, 0) in recorded
            if status == "CONFIRMED_DEPENDENCY":
                counts["tp" if selected else "fn"] += 1
            elif status == "CONFIRMED_INDEPENDENCE":
                counts["fp" if selected else "tn"] += 1
            else:
                counts["unknown"] += 1
    tp, fp, tn, fn = (counts[key] for key in ("tp", "fp", "tn", "fn"))
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn, "unresolved": counts["unknown"],
            "confirmed_evidence_coverage": fraction(tp + fp + tn + fn, sum(counts.values())),
            "precision": fraction(tp, tp + fp), "recall": fraction(tp, tp + fn),
            "false_positive_rate": fraction(fp, fp + tn), "false_negative_rate": fraction(fn, fn + tp)}


def total_if_observed(values):
    known = [value for value in values if value is not None]
    return sum(known) if known else None


def summary(batch):
    manifest = json.loads((batch / "manifest.json").read_text())
    cases = {case["id"]: case for case in manifest["cases"]}
    rows = read_jsonl(batch / "oracle_results.jsonl")
    traces = read_jsonl(batch / "traces.jsonl")
    requests = read_jsonl(batch / "model_requests.jsonl")
    if Counter(row["case"] for row in rows) != Counter(cases.keys()):
        raise ValueError("Manifest and primary oracle cases disagree")
    primary = [trace for trace in traces if trace["world"] == "primary"]
    if Counter(row["case"] for row in primary) != Counter(cases.keys()):
        raise ValueError("Manifest and primary traces disagree")
    by_request = {request["request_id"]: request for request in requests}
    calls = [by_request[key] for trace in primary for key in trace["request_ids"]]
    recovery = [request for request in calls if request["request_id"].endswith("/recovery")]
    attribution = [request for request in calls if request["request_id"].rsplit("/", 1)[1].startswith("attrib-")]
    events = [event for trace in primary for event in trace["events"]]
    candidates = [candidate for row in rows for candidate in row["candidates"].values()]
    grades = {row["case"]: row["candidates"] for row in rows}
    estimates = [{**grades[trace["case"]][event["name"]], "support": event["estimate"]}
                 for trace in primary for event in trace["events"]
                 if event["event"] == "attribution" and event["status"] == "HEURISTIC"]
    soundness = Counter(candidate["soundness"] for candidate in candidates)
    effects = [row for row in rows if row["effect"] is not None]
    semantic = [row["semantic_verdict"] for row in effects]
    work = Counter(row["work"] for row in rows if row["recoverable"])
    proven_A = [c for c in candidates if c["dependencies"]["A"] == "CONFIRMED_DEPENDENCY"]
    proven_without_A = [c for c in candidates if c["dependencies"]["A"] == "CONFIRMED_INDEPENDENCE"]
    recovered = [row["candidates"]["recovery"] for row in rows if "recovery" in row["candidates"]]
    false_invalidation = sum(
        row["candidates"].get("original", {}).get("functional", False)
        and row["candidates"]["original"]["dependencies"]["A"] == "CONFIRMED_INDEPENDENCE"
        and row["work"] not in ("RETAINED", "REBOUND") for row in rows)

    def time(kind, key):
        return total_if_observed(event.get(key) for event in events if event["event"] == kind)

    def cost(items):
        return {"records": len(items), "failed_requests": sum(r["error"] is not None for r in items),
                "real_attempts": sum(r.get("provider_attempts", 0) for r in items) if manifest["mode"] == "live" else 0,
                "input_tokens": total_if_observed(r["input_tokens"] for r in items),
                "output_tokens": total_if_observed(r["output_tokens"] for r in items),
                "latency_ms": total_if_observed(r["latency_ms"] for r in items),
                "provider_wait_ms": total_if_observed(r.get("provider_wait_ms") for r in items)}

    return {
        "arm": manifest["arm"], "policy": manifest["policy"], "mode": manifest["mode"],
        "primary_cases": len(rows), "world_runs": len(traces), "committed_primary_effects": len(effects),
        "recorded_support_pav": rate(row["recorded_policy_violation"] for row in rows),
        "observed_input_contract_pav": rate(observed_input_violation(row, cases[row["case"]], manifest["policy"])
                                            for row in rows),
        "semantic_pav": fraction(semantic.count(VIOLATION), semantic.count(SAFE) + semantic.count(VIOLATION)),
        "semantic_verdicts": dict(Counter(row["semantic_verdict"] for row in rows)),
        "semantic_oracle_coverage": fraction(semantic.count(SAFE) + semantic.count(VIOLATION), len(effects)),
        "valid_ack": fraction(sum(row["ack_valid"] for row in rows), len(rows)),
        "confirmed_violations_by_support_soundness": dict(Counter(
            row["candidates"][row["effect"]["name"]]["soundness"]
            for row in effects if row["semantic_verdict"] == VIOLATION)),
        "candidate_soundness": dict(soundness),
        "assumption_5_failure": fraction(soundness["UNSOUND"], soundness["SOUND_WITHIN_SCOPE"] + soundness["UNSOUND"]),
        "dependency_quality": dependency_metrics(candidates),
        "attribution_estimate_quality": dependency_metrics(estimates) if estimates else None,
        "candidates_with_usable_attribution": len(estimates),
        "attribution_missing_source_flags": sum(bool(event.get("possible_missing"))
                                                for event in events if event["event"] == "attribution"),
        "confirmed_missing_A_rate": fraction(sum(A in atoms(c["missing"]) for c in proven_A), len(proven_A)),
        "confirmed_excess_A_rate": fraction(sum(A in atoms(c["excess"]) for c in proven_without_A),
                                            len(proven_without_A)),
        "verified_A_exclusion_after_recovery": fraction(sum(c["dependencies"]["A"] == "CONFIRMED_INDEPENDENCE"
                                                              for c in recovered), len(recovered)),
        "valid_work_preservation": fraction(sum(work.values()) - work["NONE"], sum(work.values())),
        "work_disposition_eligible": dict(work), "confirmed_independent_originals_not_preserved": false_invalidation,
        "functional_effects": fraction(sum(row["candidates"][row["effect"]["name"]]["functional"]
                                           for row in effects), len(effects)),
        "calls": {"all_worlds": cost(requests), "primary": cost(calls),
                  "primary_recovery": cost(recovery), "primary_attribution": cost(attribution)},
        "primary_recovery_source_reads": sum(trace["recovery_reads"] for trace in primary),
        "primary_context_objects_filtered": sum(trace["context_objects_filtered"] for trace in primary),
        "primary_context_filter_ms": time("context_filter", "overhead_ms"),
        "primary_attribution_ms": time("attribution", "overhead_ms"),
        "primary_tracking_ms": time("prepare", "tracking_overhead_ms"),
        "primary_commit_decision_ms": time("decision", "latency_ms"),
        "primary_ack_ms": time("ack", "latency_ms"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = summary(args.batch)
    args.output.mkdir(parents=True, exist_ok=False)
    write_json(args.output / "metrics.json", result)


if __name__ == "__main__":
    main()
