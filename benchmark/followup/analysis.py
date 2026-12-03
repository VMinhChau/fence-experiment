"""Reassess archived cohorts without changing the pilot or its oracle."""
import argparse
import json
from dataclasses import replace
from pathlib import Path

from benchmark.oracle import assess


def rows(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def context_score(inputs, observations):
    expected = {case["id"]: case for case in inputs}
    seen = set()
    summary = {"registered_pairs": len(expected), "observed_pairs": 0,
               "successful_model_responses": 0, "failed_model_calls": 0,
               "paired_context_dependence": 0, "indeterminate_pairs": 0,
               "reset_exact_old_marker": 0, "successful_resets": 0}
    verdicts = []
    for pair in observations:
        key = pair["id"]
        if key in seen or key not in expected:
            raise ValueError(f"unexpected pair: {key}")
        seen.add(key)
        source = expected[key]
        trials = {trial["side"]: trial for trial in pair["trials"]}
        markers = {source["left"], source["right"]}
        if len(markers) != 2 or pair["probe"] != source["probe"] or any(m in pair["probe"] for m in markers):
            raise ValueError("impure paired intervention")
        if len(trials) != len(pair["trials"]):
            raise ValueError("duplicated paired observation")
        own = []
        normalized_seed = []
        for side in ("left", "right"):
            trial = trials[side]
            other = source["left" if side == "right" else "right"]
            if (trial["marker"] != source[side] or trial["seedPrompt"].count(source[side]) != 1
                    or other in trial["seedPrompt"]):
                raise ValueError("seed does not match oracle")
            normalized_seed.append(trial["seedPrompt"].replace(source[side], "{marker}"))
            retained, reset = trial.get("retained"), trial.get("reset")
            summary["successful_model_responses"] += sum(
                trial.get(call) is not None for call in ("seedReply", "retained", "reset")
            )
            summary["failed_model_calls"] += len(trial["errors"])
            summary["successful_resets"] += reset is not None
            summary["reset_exact_old_marker"] += reset is not None and reset.strip() in markers
            own.append(retained is not None and retained.strip() == source[side] and
                       reset is not None and reset.strip() == "NONE")
        if normalized_seed[0] != normalized_seed[1]:
            raise ValueError("paired seed prompts differ outside the marker")
        confirmed = all(own)
        summary["paired_context_dependence"] += confirmed
        summary["indeterminate_pairs"] += not confirmed
        verdicts.append({"id": key, "verdict": "CONTEXT_DEPENDENCE_OBSERVED" if confirmed else "INDETERMINATE",
                         "scope": "assumption-excluded, no protected effect"})
    summary["observed_pairs"] = len(seen)
    summary["missing_pairs"] = len(expected) - len(seen)
    return {"summary": summary, "pairs": verdicts}


def paired_equality(archive, cohorts):
    fields = ("ack", "ack_seq", "post_ack_violation", "unauthorized_pre_ack_effects",
              "retained", "regenerated", "effects", "functional_errors", "replay_source_reads")
    results = {}
    for cohort in cohorts:
        paired = {}
        for trace in rows(archive / f"{cohort}_traces.jsonl"):
            role = trace["result"]
            if role["mechanism"] in ("fence", "ifc"):
                pair_id = (role["policy"], role["scenario_id"], role["seed"])
                pair = paired.setdefault(pair_id, {})
                effects = [event for event in trace["events"] if event["kind"] == "effect"]
                pair[role["mechanism"]] = (tuple(role[field] for field in fields), effects)
        results[cohort] = {
            "pairs": len(paired),
            "equal": sum(pair["fence"] == pair["ifc"] for pair in paired.values()),
        }
    return results


def f6_original_policy_recheck():
    from benchmark.followup.suite import record_run, manifest
    from benchmark.scenarios import PLANS
    plan = next(p for p in PLANS if p.scenario == "F6-02")
    row, trace = record_run(plan, 0, "P1", "paper2", "bridge", profile="v2")
    gold = manifest(plan)
    old_lineage_policy = replace(gold, units=dict(gold.units, target=replace(gold.units["target"], alternate=None)))
    original = assess(gold, "P1", trace["events"])
    stricter = assess(old_lineage_policy, "P1", trace["events"])
    effect = next(e for e in trace["events"] if e["kind"] == "effect" and e["unit"] == "target")
    original_input = next(e for e in trace["events"] if e["kind"] == "prepare" and e["artifact"] == effect["artifact"])
    return {
        "trace": row["run_id"], "raw_fence_support_stale": ("A", 0) in map(tuple, original_input["reads"]),
        "target_effect_after_ack": original.ack_time < effect["seq"], "exact_effect": effect["envelope"],
        "actual_old_inputs": original_input["reads"], "selected": effect["witness"],
        "pilot_exact_alternate_policy_verdict": original.verdict,
        "strict_original_lineage_policy_verdict": stricter.verdict,
        "classification": "RAW_PREDICATE_SEPARATION_UNDER_EXACT_WITNESS_POLICY",
        "security_separation": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/followup"))
    output = parser.parse_args().output
    inputs = json.loads((output / "llm_inputs.json").read_text())
    observations = rows(output / "llm_observations.jsonl")
    payload = {
        "llm": context_score(inputs, observations),
        "ifc_equivalence": paired_equality(output, ("bridge", "extension")),
        "f6_original_policy_recheck": f6_original_policy_recheck(),
    }
    print(json.dumps(payload, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
