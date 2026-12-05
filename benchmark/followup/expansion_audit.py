"""Compare fresh G2 runs with archived records and score the G4 pilot contrasts."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path


ORIGINAL = "followup/original_baselines_20261130_v1"
COHORTS = (
    ("original-P1/raw/original-v1-p1.jsonl", f"{ORIGINAL}/raw/original-v1-p1.jsonl"),
    ("original-P2/raw/original-v1-p2.jsonl", f"{ORIGINAL}/raw/original-v1-p2.jsonl"),
    ("original-extension/extension.jsonl", f"{ORIGINAL}/extension.jsonl"),
    ("bridge/bridge.jsonl", "followup/fidelity_v3/bridge.jsonl"),
    ("extension/extension.jsonl", "followup/fidelity_v3/extension.jsonl"),
    ("lifecycle-v3/lifecycle.jsonl", "followup/lifecycle_20261130_v3/lifecycle.jsonl"),
)
MECHANISMS = ("fence", "ifc", "paper1", "paper2", "ietf")
F6_CASES = ("F6-X1", "F6-X2")


def rows(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def compare_cohorts(fresh, results):
    report = []
    for current, archived in COHORTS:
        observed = (fresh / current).read_bytes()
        expected = (results / archived).read_bytes()
        if not observed.splitlines():
            raise ValueError(f"Empty cohort: {current}")
        report.append({"archive": archived, "rows": len(observed.splitlines()),
                       "fresh_sha256": sha256(observed).hexdigest(),
                       "archive_sha256": sha256(expected).hexdigest(),
                       "byte_equal": observed == expected})
    return report


def f6_observations(fresh):
    observations = []
    seen = set()
    for trace in rows(fresh / "extension/extension_traces.jsonl"):
        run = trace["result"]
        case, arm, seed = run["scenario_id"], run["mechanism"], run["seed"]
        # The first three schedules commit before ACK. P2 has no extra grant in
        # these fixtures, so P1 is the reported comparison.
        if run["policy"] != "P1" or case not in F6_CASES or arm not in MECHANISMS or seed < 3:
            continue
        key = (case, arm, seed)
        if key in seen:
            raise ValueError(f"Duplicate F6 observation: {key}")
        seen.add(key)
        events = trace["events"]
        counts = Counter(event["purpose"] for event in events if event["kind"] == "read" and event["granted"])
        if sum(count for purpose, count in counts.items() if purpose.endswith(":replay")) != run["replay_source_reads"]:
            raise ValueError(f"Replay read count disagrees with ledger: {key}")
        oracle = trace["oracle"]
        targets = [effect for effect in oracle["effects"] if effect["unit"] == "target"]
        if (run["ack"] != "VALID" or run["post_ack_violation"] is not False or len(targets) != 1
                or not all(e["post_ack"] and e["functional"] and e["authorized"] for e in oracle["effects"])):
            raise ValueError(f"Unexpected F6 effect: {key}")
        observations.append({
            "case": case, "arm": arm, "seed": seed, "ack_contract": run["ack_contract"],
            "valid_effects": len(oracle["effects"]), "target_artifact": targets[0]["artifact"],
            "reads_by_purpose": dict(counts), "all_granted_reads": sum(counts.values()),
            "replay_reads": run["replay_source_reads"],
        })
    expected = {(case, arm, seed) for case in F6_CASES for arm in MECHANISMS for seed in range(3, 8)}
    if seen != expected:
        raise ValueError("F6 comparison missed a preregistered case, arm or schedule")
    groups = defaultdict(Counter)
    for row in observations:
        groups[f"{row['case']}/{row['arm']}"].update(
            schedules=1, valid_effects=row["valid_effects"], target_retained=row["target_artifact"] == "target:old",
            alternate_reads=row["reads_by_purpose"]["exact_alternate"], replay_reads=row["replay_reads"],
            all_granted_reads=row["all_granted_reads"],
        )
    return {"groups": dict(groups), "observations": observations}


def matched_observations(results):
    match = {}
    for mode in ("mock", "replay"):
        path = results / f"phase10ah-matched-ifc-{mode}-20261204/paired_cases.jsonl"
        records = rows(path)
        match[mode] = {
            "primary_changed_a_pairs": len(records),
            "same_oracle_pairs": sum(row["oracle"]["v2"] == row["oracle"]["ifc-filtered"] for row in records),
        }

    compaction = rows(results / "phase10ah-compaction-extended-groq.eaPSo2/study/worlds.jsonl")
    groups = defaultdict(dict)
    for row in compaction:
        key = tuple(row[field] for field in ("policy", "case", "repeat", "world"))
        if row["profile"] in groups[key]:
            raise ValueError(f"Duplicate compaction arm: {key}")
        groups[key][row["profile"]] = row
    fields = ("work", "committed", "effect_support", "recorded_policy_violation", "recovery_reads", "recovery_requests")
    match["live_compaction"] = {
        "pairs": len(groups),
        "same_observed_outcomes": sum(
            all(arms["v2"][field] == arms["ifc-filtered"][field] for field in fields) for arms in groups.values()
        ),
        "committed_without_functional_work_by_arm": dict(Counter(
            row["profile"] for row in compaction if row["committed"] and row["work"] == "NONE"
        )),
        "work_outcomes_by_arm": {
            arm: dict(Counter(row["work"] for row in compaction if row["profile"] == arm))
            for arm in ("v2", "ifc-filtered")
        },
    }

    git_runs = rows(results / "phase10-git-requests-live.PGsjMb/study/oracle_results.jsonl")
    fields = ("case", "world", "expected_protocol", "functional", "original_correct", "status", "violations")
    by_arm = {
        arm: sorted(tuple(row[field] for field in fields) for row in git_runs if row["arm"] == arm)
        for arm in ("v0", "v2", "ifc-filtered")
    }
    match["live_requests"] = {
        "runs_by_arm": {arm: len(values) for arm, values in by_arm.items()},
        "passes_by_arm": {
            arm: sum(row["arm"] == arm and row["status"] == "PASS" for row in git_runs) for arm in by_arm
        },
        "same_observed_outcomes": by_arm["v0"] == by_arm["v2"] == by_arm["ifc-filtered"],
    }
    return match


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fresh", type=Path, required=True)
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cohorts = compare_cohorts(args.fresh, args.results)
    audit = {
        "g2": {"compared_rows": sum(row["rows"] for row in cohorts), "cohorts": cohorts},
        "g4": {"f6": f6_observations(args.fresh), "matched": matched_observations(args.results)},
    }
    with args.output.open("x", encoding="utf-8") as stream:
        print(json.dumps(audit, indent=2, sort_keys=True), file=stream)
    if not all(row["byte_equal"] for row in cohorts):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
