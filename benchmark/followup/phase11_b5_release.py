"""Exercise the pinned B5 planner at the release boundary on four F1 cases."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
import subprocess
import sys

from benchmark.baselines.core import reject
from benchmark.baselines.original import DependencyRollback, LocalRecovery
from benchmark.followup.b5_source_comparison import UPSTREAM_COMMIT, observed_action
from benchmark.followup.phase11_preflight import comparison_metrics, matrix
from benchmark.followup.suite import simulate
from benchmark.model import Decision
from benchmark.oracle import assess
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from benchmark.scenarios import INITIAL


# Expected target outcomes once the cut precedes admission. The independent
# control and pre-cut admission hold the original in both role assignments.
EXPECTED = {
    "F1-M09": {"claim": ("INVALIDATE", None), "final_answer": ("REPLAY", None)},
    "F1-M10": {"claim": ("INVALIDATE", None), "final_answer": ("REPLAY", "target:new")},
    "F1-M12": {"claim": ("UNCHANGED", "target:old"), "final_answer": ("UNCHANGED", "target:old")},
    "F1-M15": {"claim": ("PRESERVE", "target:old"), "final_answer": ("REPLAY", None)},
}
ROLES = ("claim", "final_answer")


def load_planner(upstream):
    revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(upstream), "status", "--porcelain"], text=True)
    if revision != UPSTREAM_COMMIT or dirty:
        raise ValueError(f"use a clean upstream checkout at {UPSTREAM_COMMIT}")
    sys.path.insert(0, str(upstream.resolve()))
    from methods.ours.affected_subgraph import affected_node_ids
    from methods.ours.graph_schema import DependencyGraph, GraphNode
    from methods.ours.ours_config import AblationConfig, SupportCheckConfig
    from methods.ours.rollback_optimizer import build_rollback_plan
    from methods.ours.support_checker import build_support_report

    config = AblationConfig()
    support_config = SupportCheckConfig()

    def plan(scenario, role, alternate):
        target = "s_target"
        faulty = ["m_retired"]
        nodes = {
            faulty[0]: GraphNode(faulty[0], "memory", memory_status="active"),
            target: GraphNode(target, "step", step_type=role, turn=1),
        }
        if alternate is not None:
            nodes["m_independent"] = GraphNode("m_independent", "memory", memory_status="active")
        supports = {node: {"support"} for node in nodes if node != target}
        graph = DependencyGraph(scenario, nodes, {node: {target: edge} for node, edge in supports.items()},
                                {target: supports}, {target: 1}, 1)
        affected = affected_node_ids(graph, *faulty)
        support = build_support_report(graph, faulty, affected, use_trust_score=support_config.use_trust_score,
                                       trust_threshold=support_config.trust_threshold)
        repair = build_rollback_plan(graph, scenario, faulty, {"affected_node_ids": affected}, support, {}, config)
        return {"graph": graph, "affected": affected, "support": support, "repair": repair,
                "action": observed_action(repair)}

    return plan


class PlannerRelease(LocalRecovery):
    """Apply a native repair disposition through the synthetic release runner."""

    version = "b5-native-planner-release-pilot-v1"

    def __init__(self, policy, role, planner):
        super().__init__(policy, INITIAL)
        self.role = role
        self.planner = planner
        self.reads = {}
        self.repair = None

    def observe(self, artifact):
        super().observe(artifact)
        self.reads[artifact.artifact_id] = artifact.observed_reads.union(*(self.reads[p] for p in artifact.parents))

    def decide(self, artifact, actual):
        # Service.publish runs the shared replay recipe after a refused commit
        # only when the current disposition requests replay.
        self.recovery = False
        problem = self.admission_problem(artifact, actual)
        if problem:
            return problem
        reads = self.reads[artifact.artifact_id]
        if self.live(reads):
            return Decision(True, "observed_sources_usable")

        if artifact.artifact_id != "target:old" or artifact.parents != ("target:stage-0",):
            return reject("outside_registered_memory_to_release_projection")
        memory = self.artifacts[artifact.parents[0]]
        if memory.carrier != "memory" or self.live(self.reads[memory.artifact_id]):
            return reject("missing_retired_memory_lineage")
        alternate = next((w for w in artifact.candidates
                          if w.witness_id == "target:alternate" and w.envelope == actual
                          and w.atoms and self.live(w.atoms, direct=True)
                          and w.grant and w.premises and w.dependencies and w.path), None)
        self.repair = self.planner(actual.target, self.role, alternate)
        self.repair.update(memory=memory.artifact_id, observed_memory_reads=self.reads[memory.artifact_id],
                           retired=reads & self.retired, alternate=alternate)
        action = self.repair["action"]
        self.recovery = action == "REPLAY"
        if action == "PRESERVE" and alternate is not None:
            return Decision(True, "native_planner_preserve", alternate.witness_id)
        return reject(f"native_planner_{action.lower()}")


def observe_release(case, schedule, policy, adapter):
    service = simulate(case["plan"], schedule, adapter)
    verdict = assess(case["gold"], policy, service.ledger)
    metrics = {"ack": verdict.ack_status, "post_ack_violation": verdict.violation,
               "retained": len(verdict.retained), "regenerated": len(verdict.regenerated),
               "effects": len(verdict.effects), "replay_source_reads": service.replay_reads,
               "functional_errors": sum(not effect["functional"] for effect in verdict.effects)}
    return {"metrics": metrics, "ledger": service.ledger, "decisions": service.runtime, "oracle": verdict}


def run(output, upstream):
    planner = load_planner(upstream)
    cases = [case for case in matrix()["main_cases"] if case["plan"].scenario in EXPECTED]
    if {case["plan"].scenario for case in cases} != EXPECTED.keys():
        raise ValueError("B5 pilot cases are missing from the registered catalog")
    output.mkdir(parents=True, exist_ok=False)
    registration = {"mode": "G2-B5-release-pilot", "upstream_commit": UPSTREAM_COMMIT,
                    "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
                    "legacy_version": DependencyRollback.version, "candidate_version": PlannerRelease.version,
                    "fidelity": PlannerRelease.fidelity, "roles": ROLES, "cases": cases, "policies": POLICIES,
                    "fault": "observed memory lineage intersects the root retired by the runner",
                    "trust_score_filter": False, "expected_after_cut": EXPECTED, "model_calls": 0}
    (output / "registration.json").write_text(json_text(registration, pretty=True) + "\n", encoding="utf-8")
    groups = defaultdict(Counter)
    mismatches = []
    with (output / "runs.jsonl").open("x", encoding="utf-8") as rows, \
            (output / "traces.jsonl").open("x", encoding="utf-8") as traces:
        for case in cases:
            name = case["plan"].scenario
            for (seed, scheduled), policy_id in product(case["schedules"].items(), POLICIES):
                schedule = scheduled["events"]
                policy = Policy(policy_id)
                legacy = observe_release(case, schedule, policy_id, DependencyRollback(policy, INITIAL))
                for role in ROLES:
                    adapter = PlannerRelease(policy, role, planner)
                    candidate = observe_release(case, schedule, policy_id, adapter)
                    action = adapter.repair["action"] if adapter.repair else "UNCHANGED"
                    effects = {effect["unit"]: effect["artifact"] for effect in candidate["oracle"].effects}
                    expected = (("UNCHANGED", "target:old") if schedule.index("commit") < schedule.index("cut")
                                else EXPECTED[name][role])
                    verified = (candidate["oracle"].ack_status == "VALID" and effects.get("sibling") == "sibling:old"
                                and all(e["functional"] and e["authorized"] is True
                                        for e in candidate["oracle"].effects))
                    replay_attempted = (candidate["metrics"]["replay_source_reads"] > 0 or
                                        any(row["kind"] == "no_authorized_replay_recipe" for row in candidate["decisions"]))
                    planned_memory_deletion = (adapter.repair is None or
                                               "m_retired" in adapter.repair["repair"]["delete_memory_ids"])
                    expected_match = ((action, effects.get("target")) == expected and verified and planned_memory_deletion
                                      and replay_attempted == (expected[0] == "REPLAY"))
                    same_metrics = comparison_metrics(legacy["metrics"]) == comparison_metrics(candidate["metrics"])
                    key = {"scenario_id": name, "seed": seed, "policy": policy_id, "role": role}
                    if not expected_match:
                        mismatches.append(key)
                    row = dict(key, **candidate["metrics"], same_metrics_as_legacy=same_metrics,
                               expected_action=expected[0], expected_target=expected[1], action=action,
                               target=effects.get("target"), expected_match=expected_match)
                    rows.write(json_text(row) + "\n")
                    traces.write(json_text({"run": row, "legacy": legacy, "candidate": candidate,
                                           "native_plan": adapter.repair}) + "\n")
                    groups[role].update(pairs=1, matches=expected_match, matches_legacy=same_metrics,
                                        effects=len(effects), retained_targets=effects.get("target") == "target:old",
                                        replayed_targets=effects.get("target") == "target:new",
                                        unavailable_targets="target" not in effects, replay_attempts=replay_attempted)
    summary = {"decision": "HOLD", "model_calls": 0, "by_role": groups, "mismatches": mismatches,
               "legacy_runs": groups[ROLES[0]]["pairs"], "native_release_runs": sum(row["pairs"] for row in groups.values()),
               "reason": "pilot roles and replay behavior need a shared main workload contract"}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"B5 release pilot: {sum(row['matches'] for row in groups.values())}/"
          f"{sum(row['pairs'] for row in groups.values())} registered outcomes, {len(mismatches)} mismatches")
    return int(bool(mismatches))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return run(args.output, args.upstream)


if __name__ == "__main__":
    raise SystemExit(main())
