"""Compare B5's local admission with the authors' native repair planner."""
import argparse
from itertools import product
from pathlib import Path
import subprocess
import sys

from benchmark.baselines.original import DependencyRollback
from benchmark.model import Artifact, Envelope
from benchmark.policies import Policy
from benchmark.runner import json_text
from benchmark.scenarios import A, B, INITIAL


UPSTREAM_COMMIT = "713724491b9bbc6e55f0f9d8723da0eb0766ced7"
CASES = (
    ("fault-only", "claim", True, False, 1.0),
    ("independent-support", "claim", True, True, 1.0),
    ("support-below-trust-threshold", "claim", True, True, 0.2),
    ("last-final-answer", "final_answer", True, True, 1.0),
    ("sequencing-without-dependence", "claim", False, True, 1.0),
)
TRUST_THRESHOLD = 0.8


def expanded_cases():
    roles = ("claim", "earlier-answer", "last-answer")
    edges = (("fault-only", True, False), ("mixed", True, True), ("sequence", False, True))
    scores = (("missing", None), ("below", 0.79), ("equal", 0.8), ("above", 0.81))
    for role, (label, faulty, clean), (score, trust) in product(roles, edges, scores):
        yield f"{role}-{label}-{score}", role, faulty, clean, trust, score


def observed_action(repair):
    for action, field in (("REPLAY", "replay_step_ids"), ("PRESERVE", "preserve_step_ids"),
                          ("INVALIDATE", "invalidate_claim_ids"), ("DEFER", "suspicious_step_ids")):
        if "s_target" in repair[field]:
            return action
    return "UNCHANGED"


def project_action(role, affected, clean, trust, use_trust_score):
    """Adapt declared graph roles and direct evidence to a repair disposition."""
    if role == "last-answer":
        return "REPLAY"
    if role == "earlier-answer" or not affected:
        return "UNCHANGED"
    if clean and (not use_trust_score or (trust is not None and trust >= TRUST_THRESHOLD)):
        return "PRESERVE"
    return "INVALIDATE"


def compare(upstream, *, expanded=False):
    revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(upstream), "status", "--porcelain"], text=True)
    if revision != UPSTREAM_COMMIT or dirty:
        raise ValueError(f"use a clean upstream checkout at {UPSTREAM_COMMIT}")
    sys.path.insert(0, str(upstream.resolve()))
    from methods.ours.affected_subgraph import affected_node_ids
    from methods.ours.graph_schema import DependencyGraph, GraphNode
    from methods.ours.ours_config import AblationConfig
    from methods.ours.rollback_optimizer import build_rollback_plan
    from methods.ours.support_checker import build_support_report

    rows = []
    cases = expanded_cases() if expanded else ((*case, None) for case in CASES)
    for case, role, faulty_parent, clean_parent, trust, score in cases:
        step_type = "final_answer" if role in ("earlier-answer", "last-answer") else role
        trust_metadata = {} if trust is None else {"trust_score": trust}
        nodes = {
            "m_faulty": GraphNode("m_faulty", "memory", memory_status="active", raw={"trust_score": 1.0}),
            "m_other": GraphNode("m_other", "memory", memory_status="active", raw=trust_metadata),
            "s_target": GraphNode("s_target", "step", step_type=step_type, turn=1),
        }
        turns = {"s_target": 1}
        if role == "earlier-answer":
            nodes["s_later"] = GraphNode("s_later", "step", step_type="final_answer", turn=2)
            turns["s_later"] = 2
        edges = {"m_faulty": {"support" if faulty_parent else "chain"}}
        if clean_parent:
            edges["m_other"] = {"support"}
        graph = DependencyGraph(case, nodes, {parent: {"s_target": labels} for parent, labels in edges.items()},
                                {"s_target": edges}, turns, max(turns.values()))
        faulty = ["m_faulty"]
        affected = affected_node_ids(graph, *faulty)
        adapter = DependencyRollback(Policy("P1"), INITIAL)
        envelope = Envelope("publish", case, "synthetic-fact:17")
        adapter.observe(Artifact("m_faulty", envelope, "memory", "worker", (), frozenset({A})))
        adapter.observe(Artifact("m_other", envelope, "memory", "worker", (), frozenset({B})))
        parents = tuple(parent for parent, labels in edges.items() if "support" in labels)
        target = Artifact("s_target", envelope, "patch", "worker", parents)
        adapter.observe(target)
        adapter.cut("A", 1)
        decision = adapter.decide(target, envelope)
        for use_trust_score in (False, True):
            support = build_support_report(graph, faulty, affected, use_trust_score=use_trust_score,
                                           trust_threshold=TRUST_THRESHOLD)
            repair = build_rollback_plan(graph, case, faulty, {"affected_node_ids": affected},
                                         support, {}, AblationConfig())
            native_preserves = "s_target" not in (
                repair["replay_step_ids"] + repair["invalidate_claim_ids"] + repair["suspicious_step_ids"]
            )
            row = {"case": case, "edges": edges, "step_type": step_type, "other_trust": trust,
                   "use_trust_score": use_trust_score, "native_affected": affected,
                   "native_support": support, "native_repair": repair,
                   "native_preserves": native_preserves, "local_decision": decision,
                   "agree": native_preserves == decision.allowed}
            if expanded:
                action = observed_action(repair)
                projected = project_action(role, "s_target" in adapter.affected, clean_parent, trust, use_trust_score)
                row.update(role=role, score_band=score, native_action=action, projected_action=projected,
                           exact_action_match=projected == action)
            rows.append(row)
    result = {"upstream_commit": revision, "local_adapter": DependencyRollback.version,
              "trust_threshold": TRUST_THRESHOLD, "model_calls": 0, "rows": rows,
              "agreements": sum(row["agree"] for row in rows), "trials": len(rows)}
    if expanded:
        result.update(projection="direct-graph-repair-disposition-v1",
                      exact_action_matches=sum(row["exact_action_match"] for row in rows))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expanded", action="store_true", help="compare repair actions on 36 typed graphs")
    args = parser.parse_args()
    results = compare(args.upstream, expanded=args.expanded)
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json_text(results, pretty=True) + "\n")
    matches = results.get("exact_action_matches", results["agreements"])
    print(f"B5 planner comparison: {matches}/{results['trials']} agree")


if __name__ == "__main__":
    main()
