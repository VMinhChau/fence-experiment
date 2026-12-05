"""Check B9's local whole-candidate rule against the published CTA predicate."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path

from benchmark.baselines.fidelity import ReservationCommitGate
from benchmark.model import Artifact, Envelope, Justification
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from benchmark.scenarios import A, B, C, INITIAL


FIELDS = ("live_grant", "current_premises", "ready_dependencies", "exact_effect", "eligible_path")
IDS = ("target:original", "target:alternate")


def witness_fixture(first, second):
    envelope = Envelope("publish", "synthetic-release", "release-summary:17")
    witnesses = []
    flags = (first, second)
    for name, live_atom, (grant, premises, dependencies, exact, path) in zip(IDS, (B, C), flags, strict=True):
        scope = envelope if exact else replace(envelope, payload="other-valid-summary:19")
        witnesses.append(Justification(name, scope, frozenset({live_atom if grant else A}),
                                       premises=premises, dependencies=dependencies, path=path))
    return Artifact("target:old", envelope, "patch", "worker", (), candidates=tuple(witnesses))


def run_case(policy_id, first, second):
    artifact = witness_fixture(first, second)
    gate = ReservationCommitGate(Policy(policy_id), INITIAL)
    gate.observe(artifact)
    gate.cut("A", 1)
    decision = gate.decide(artifact, artifact.envelope)

    # This expectation uses only registered truth values, not the local proofs.
    flags = first, second
    eligible = [name for name, candidate in zip(IDS, flags, strict=True) if all(candidate)]
    matches = decision.allowed == bool(eligible) and (not decision.allowed or decision.witness_id in eligible)
    return {"policy": policy_id, "candidates": [dict(zip(FIELDS, fields, strict=True)) for fields in flags],
            "eligible": eligible, "decision": decision, "matches_expected": matches,
            "complete_slot_coverage_without_eligible_candidate": not eligible and all(a or b for a, b in zip(*flags))}


def run(output):
    masks = tuple(product((False, True), repeat=len(FIELDS)))
    output.mkdir(parents=True, exist_ok=False)
    registration = {"basis": "CommitGate v2 section 3 whole-candidate predicate",
                    "scope": "local synthetic exact-effect decisions", "clauses": FIELDS, "policies": POLICIES,
                    "candidates": IDS, "witness_state_count": len(masks),
                    "adapter_version": ReservationCommitGate.version, "model_calls": 0}
    (output / "registration.json").write_text(json_text(registration, pretty=True) + "\n", encoding="utf-8")
    counts = Counter()
    with (output / "runs.jsonl").open("x", encoding="utf-8") as stream:
        for policy, first, second in product(POLICIES, masks, masks):
            row = run_case(policy, first, second)
            stream.write(json_text(row) + "\n")
            counts.update(runs=1, matched=row["matches_expected"], allowed=row["decision"].allowed,
                          refused=not row["decision"].allowed,
                          union_only=row["complete_slot_coverage_without_eligible_candidate"])
    (output / "summary.json").write_text(json_text(counts, pretty=True) + "\n", encoding="utf-8")
    print(f"Whole-candidate checks: {counts['matched']}/{counts['runs']} matched")
    return int(counts["matched"] != counts["runs"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    return run(parser.parse_args().output)


if __name__ == "__main__":
    raise SystemExit(main())
