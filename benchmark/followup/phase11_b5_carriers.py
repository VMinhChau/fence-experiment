"""Check the upstream B5 release projection across F2 queues and F6 witnesses."""

import argparse
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
from itertools import product
from pathlib import Path

from benchmark.baselines.core import reject
from benchmark.baselines.original import DependencyRollback
from benchmark.followup.phase11_b5_release import (
    ROLES, UPSTREAM_COMMIT, PlannerRelease, load_planner, observe_release,
)
from benchmark.followup.phase11_preflight import comparison_metrics, matrix
from benchmark.model import Decision
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from benchmark.scenarios import INITIAL


SCOPE = ("F2-M", "F6-M")


class PlannerCarrierRelease(PlannerRelease):
    """Project a recorded memory ancestor through inert carrier transfers."""

    version = "b5-native-planner-carrier-pilot-v1"

    def decide(self, artifact, actual):
        self.recovery = False
        problem = self.admission_problem(artifact, actual)
        if problem:
            # The shared runner may generate a replacement from current reads
            # even when the original handle cannot be used for this effect.
            self.recovery = problem.reason == "source_operation_revoked"
            return problem

        reads = self.reads[artifact.artifact_id]
        if self.live(reads):
            return Decision(True, "observed_sources_usable")
        if artifact.artifact_id != "target:old":
            return reject("outside_registered_memory_to_release_projection")

        pending = list(artifact.parents)
        seen = set()
        memories = []
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            seen.add(name)
            parent = self.artifacts[name]
            if parent.carrier == "memory" and not self.live(self.reads[name]):
                memories.append(name)
            pending.extend(parent.parents)
        if len(memories) != 1:
            return reject("expected_one_retired_memory_ancestor")

        alternate = next((w for w in artifact.candidates
                          if w.witness_id == "target:alternate" and w.envelope == actual
                          and w.atoms and self.live(w.atoms, direct=True)
                          and w.grant and w.premises and w.dependencies and w.path), None)
        memory = memories[0]
        self.repair = self.planner(actual.target, self.role, alternate)
        self.repair.update(memory=memory, observed_memory_reads=self.reads[memory], ancestor_ids=sorted(seen),
                           retired=reads & self.retired, alternate=alternate)
        action = self.repair["action"]
        self.recovery = action == "REPLAY"
        if action == "PRESERVE" and alternate is not None:
            return Decision(True, "native_planner_preserve", alternate.witness_id)
        return reject(f"native_planner_{action.lower()}")


def expectation(gold, events, policy_id, role):
    """Use the registered effect contract rather than the adapter's evidence."""
    unit = gold.units["target"]
    if events.index("commit") < events.index("cut"):
        return "UNCHANGED", "target:old"
    current = (gold.initial - {(gold.root, 0)}) | gold.replacement
    replay = "target:new" if unit.replay and unit.replay <= current else None
    if unit.handles - current:
        return "HANDLE_BLOCK", replay
    continuation = policy_id == "P2" and gold.root in gold.continued_use
    if unit.original <= current or continuation:
        return "UNCHANGED", "target:old"
    if role == "final_answer":
        return "REPLAY", replay
    if unit.alternate and unit.alternate <= current:
        return "PRESERVE", "target:old"
    return "INVALIDATE", None


def record_case(case, events, seed, policy_id, role, adapter, legacy):
    result = observe_release(case, events, policy_id, adapter)
    oracle = result["oracle"]
    old_decision, = (x for x in result["decisions"] if x["kind"] == "decision" and x["artifact"] == "target:old")
    targeted = {effect["unit"]: effect["artifact"] for effect in oracle.effects}
    if adapter.repair is not None:
        action = adapter.repair["action"]
    elif old_decision["reason"] == "source_operation_revoked":
        action = "HANDLE_BLOCK"
    else:
        action = "UNCHANGED" if old_decision["allowed"] else "UNPROJECTED"
    expected_action, expected_target = expectation(case["gold"], events, policy_id, role)
    recipe_unavailable = any(x["kind"] == "no_authorized_replay_recipe" for x in result["decisions"])
    attempted = recipe_unavailable or result["metrics"]["replay_source_reads"] > 0
    plan = case["plan"]
    kinds = Counter(event["kind"] for event in result["ledger"])
    expected_dispatch = int(plan.scenario.startswith("F2-"))
    same_observations = [x for x in result["ledger"] if x["kind"] in ("prepare", "read", "attest")
                         and x.get("artifact") != "target:new" and x.get("purpose") != "target:replay"]
    legacy_observations = [x for x in legacy["ledger"] if x["kind"] in ("prepare", "read", "attest")
                           and x.get("artifact") != "target:new" and x.get("purpose") != "target:replay"]
    # Sequence numbers can shift due to differences in replay and emission.
    observations_match = ([{k: v for k, v in x.items() if k != "seq"} for x in same_observations] ==
                          [{k: v for k, v in x.items() if k != "seq"} for x in legacy_observations])
    plan_matches = (adapter.repair is None or "m_retired" in adapter.repair["repair"]["delete_memory_ids"])
    verified = (oracle.ack_status == "VALID" and targeted.get("sibling") == "sibling:old"
                and all(e["functional"] and e["authorized"] is True for e in oracle.effects)
                and kinds["dequeue_dispatch"] == expected_dispatch and kinds["channel_receive"] == 1
                and kinds["attest"] == bool(plan.alternate) and observations_match and plan_matches)
    matched = (verified and (action, targeted.get("target")) == (expected_action, expected_target)
               and attempted == (expected_action in ("REPLAY", "HANDLE_BLOCK")))
    row = {"scenario_id": plan.scenario, "seed": seed, "policy": policy_id, "role": role,
           "action": action, "target": targeted.get("target"), "expected_action": expected_action,
           "expected_target": expected_target, "expected_match": matched, "replay_requested": attempted,
           "recipe_unavailable": recipe_unavailable, "same_observations": observations_match,
           "matches_legacy": comparison_metrics(result["metrics"]) == comparison_metrics(legacy["metrics"]),
           **result["metrics"]}
    return row, {"run": row, "candidate": result, "legacy": legacy, "native_plan": adapter.repair}


def run(output, upstream):
    planner = load_planner(upstream)
    all_cases = matrix()["main_cases"]
    cases = [case for case in all_cases if case["plan"].scenario.startswith(SCOPE)]
    without_memory = [case["plan"].scenario for case in all_cases if "memory" not in case["plan"].chain[:-1]]
    if len(cases) != 33 or any(len(case["schedules"]) != 8 for case in cases):
        raise ValueError("F2/F6 carrier pilot no longer matches the registered case inventory")
    registration = {"mode": "G2-B5-carrier-pilot", "upstream_commit": UPSTREAM_COMMIT,
                    "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(), "cases": cases,
                    "candidate_version": PlannerCarrierRelease.version, "legacy_version": DependencyRollback.version,
                    "fidelity": PlannerCarrierRelease.fidelity, "primary_role": "claim", "sensitivity_role": "final_answer",
                    "role_basis": "standalone release payload; last dialogue answer is a sensitivity assignment",
                    "replay": "registered fixture recipe only; absent recipes cannot emit a replacement",
                    "cut": "retired memory lineage diagnosed from observed provenance and authority events",
                    "cases_without_explicit_memory_ancestor": without_memory, "policies": POLICIES, "model_calls": 0}
    output.mkdir(parents=True, exist_ok=False)
    (output / "registration.json").write_text(json_text(registration, pretty=True) + "\n", encoding="utf-8")
    groups = defaultdict(Counter)
    mismatches = []
    with (output / "runs.jsonl").open("x", encoding="utf-8") as rows, \
            (output / "traces.jsonl.gz").open("xb") as raw, \
            gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as traces:
        for case in cases:
            plan = case["plan"]
            for (seed, schedule), policy_id in product(case["schedules"].items(), POLICIES):
                policy = Policy(policy_id, frozenset({plan.root}) if plan.continued_use else frozenset())
                events = schedule["events"]
                legacy = observe_release(case, events, policy_id, DependencyRollback(policy, INITIAL))
                for role in ROLES:
                    adapter = PlannerCarrierRelease(policy, role, planner)
                    row, trace = record_case(case, events, seed, policy_id, role, adapter, legacy)
                    rows.write(json_text(row) + "\n")
                    traces.write((json_text(trace) + "\n").encode())
                    group = f"{plan.scenario.split('-')[0]}/{role}"
                    groups[group].update(runs=1, matches=row["expected_match"], matches_legacy=row["matches_legacy"],
                                         effects=row["effects"], retained_targets=row["target"] == "target:old",
                                         regenerated_targets=row["target"] == "target:new",
                                         no_target=row["target"] is None, absent_replay_recipe=row["recipe_unavailable"])
                    if not row["expected_match"]:
                        mismatches.append({key: row[key] for key in ("scenario_id", "seed", "policy", "role")})
    total = Counter()
    for group in groups.values():
        total.update(group)
    summary = {"decision": "HOLD", "stage": "F2-F6-carrier-projection", "model_calls": 0, "totals": total,
               "by_family_and_role": groups, "legacy_runs": total["runs"] // len(ROLES), "mismatches": mismatches,
               "main_cases_without_explicit_memory_ancestor": len(without_memory),
               "reason": "remaining main cases require a projection applicability rule and scoped controls"}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"B5 F2/F6: {total['matches']}/{total['runs']} registered outcomes, {len(mismatches)} mismatches")
    return int(bool(mismatches))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return run(args.output, args.upstream)


if __name__ == "__main__":
    raise SystemExit(main())
