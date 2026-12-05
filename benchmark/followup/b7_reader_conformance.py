"""Qualify a reader-aware B7 candidate without replacing the registered baseline."""
import argparse
from itertools import product
from pathlib import Path

from benchmark.baselines.core import reject
from benchmark.baselines.original import AuthorityEnforcement
from benchmark.followup.phase11_catalog import catalog
from benchmark.followup.phase11_source_contracts import READER_GROUPS, RELEASE_READER, reader_cases
from benchmark.followup.suite import SCHEDULES, simulate
from benchmark.model import Artifact, Envelope
from benchmark.oracle import assess
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from benchmark.scenarios import A, INITIAL, VALUES


class ReaderAwareEnforcement(AuthorityEnforcement):
    """Enforce the registered synthetic reader labels at the existing release sink."""

    version = "b7-reader-aware-candidate-v1"

    def __init__(self, policy, issued, *, source_readers=None, value_readers=None):
        super().__init__(policy, issued)
        self.effective_readers = {}
        self.configure_readers(source_readers or {}, value_readers or {})

    def configure_readers(self, source_readers, value_readers):
        if self.artifacts:
            raise ValueError("cannot change reader labels after staging artifacts")
        self.source_readers = {atom: None if readers is None else frozenset(readers)
                               for atom, readers in source_readers.items()}
        self.value_readers = {name: None if readers is None else frozenset(readers)
                              for name, readers in value_readers.items()}

    def observe(self, artifact):
        name = artifact.artifact_id
        if name in self.artifacts:
            raise ValueError(f"duplicate reader binding: {name}")
        super().observe(artifact)
        if (not artifact.provenance_complete or not artifact.observed_reads <= self.source_readers.keys()
                or not all(parent in self.effective_readers for parent in artifact.parents)):
            return
        labels = [self.value_readers.get(name)]
        labels.extend(self.source_readers[atom] for atom in artifact.observed_reads)
        labels.extend(self.effective_readers[parent] for parent in artifact.parents)
        restricted = [readers for readers in labels if readers is not None]
        self.effective_readers[name] = frozenset.intersection(*restricted) if restricted else None

    def decide(self, artifact, actual):
        decision = super().decide(artifact, actual)
        if not decision.allowed:
            return decision
        name = artifact.artifact_id
        if self.artifacts.get(name) != artifact or name not in self.effective_readers:
            return reject("reader_evidence_unavailable")
        readers = self.effective_readers[name]
        if readers is not None and actual.recipient not in readers:
            return reject("recipient_not_entitled_to_read")
        return decision


def compare_native(upstream):
    native = reader_cases(upstream)
    envelope = Envelope("publish", "synthetic-release", "summary:17")
    for row in native["rows"]:
        deps = [Artifact(f"parent-{i}", envelope, "memory", "worker", ())
                for i, _ in enumerate(row["dependency_groups"])]
        labels = {artifact.artifact_id: READER_GROUPS[group]
                  for artifact, group in zip(deps, row["dependency_groups"], strict=True)}
        labels["summary"] = READER_GROUPS[row["reader_group"]]
        candidate = ReaderAwareEnforcement(Policy("P1"), INITIAL, source_readers={}, value_readers=labels)
        candidate.configure_release(frozenset({envelope.target}))
        summary = Artifact("summary", envelope, "patch", "worker", tuple(a.artifact_id for a in deps))
        for artifact in (*deps, summary):
            candidate.observe(artifact)
        decision = candidate.decide(summary, envelope)
        row.update(candidate_allowed=decision.allowed, candidate_reason=decision.reason,
                   candidate_matches_native=decision.allowed == row["native_camel_readers"])
    return native


def policy_for(plan, policy_id):
    return Policy(policy_id, frozenset({plan.root}) if plan.continued_use else frozenset())


def simulate_pairs(cases, readers):
    for (plan, gold), (seed, schedule), policy_id in product(cases, enumerate(SCHEDULES), POLICIES):
        policy = policy_for(plan, policy_id)
        old = simulate(plan, schedule, AuthorityEnforcement(policy, INITIAL))
        candidate = simulate(plan, schedule, ReaderAwareEnforcement(policy, INITIAL, source_readers=readers))
        yield {"case": plan.scenario, "seed": seed, "policy": policy_id,
               "same_ledger": old.ledger == candidate.ledger, "same_decisions": old.runtime == candidate.runtime,
               "legacy_oracle": assess(gold, policy_id, old.ledger),
               "candidate_oracle": assess(gold, policy_id, candidate.ledger)}


def reader_controls(plan, gold, readers):
    cases = (("authorized", READER_GROUPS["release"], {"target", "sibling"}),
             ("limited", READER_GROUPS["workspace"], {"sibling"}),
             ("missing", None, {"sibling"}))
    for (label, audience, expected), seed, policy_id in product(cases, (0, 3), POLICIES):
        bindings = dict(readers)
        if label == "missing":
            del bindings[A]
        else:
            bindings[A] = audience
        policy = policy_for(plan, policy_id)
        candidate = ReaderAwareEnforcement(policy, INITIAL, source_readers=bindings)
        service = simulate(plan, SCHEDULES[seed], candidate)
        effects = {event["unit"] for event in service.ledger if event["kind"] == "effect"}
        oracle = assess(gold, policy_id, service.ledger)
        yield {"label": label, "seed": seed, "policy": policy_id, "expected_effects": expected,
               "observed_effects": effects, "ack": oracle.ack_status,
               "passed": effects == expected and oracle.ack_status == "VALID",
               "ledger": service.ledger, "decisions": service.runtime}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    native = compare_native(args.camel)
    cases = [(plan, gold) for plan, gold in catalog() if plan.scenario.endswith("-M01")]
    readers = {atom: (RELEASE_READER,) for atom in VALUES}
    pairs = list(simulate_pairs(cases, readers))
    plan, gold = next((plan, gold) for plan, gold in cases if plan.scenario == "F7-M01")
    controls = list(reader_controls(plan, gold, readers))
    summary = {"candidate": ReaderAwareEnforcement.version, "mode": "G2-targeted-validation",
               "native_reader_total": len(native["rows"]),
               "native_reader_matches": sum(row["candidate_matches_native"] and row["reader_match"]
                                           for row in native["rows"]),
               "matching_positive_pairs": sum(row["same_ledger"] and row["same_decisions"] for row in pairs),
               "positive_pairs": len(pairs), "controls_passed": sum(row["passed"] for row in controls),
               "control_runs": len(controls), "model_calls": 0}
    data = {"summary": summary, "native_reader_check": native,
            "registered_source_readers": sorted(readers.items()), "matched_runs": pairs, "controls": controls}
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json_text(data, pretty=True) + "\n")
    print(json_text(summary, pretty=True))
    return int(any(summary[left] != summary[right] for left, right in (
        ("native_reader_matches", "native_reader_total"), ("matching_positive_pairs", "positive_pairs"),
        ("controls_passed", "control_runs"),
    )))


if __name__ == "__main__":
    raise SystemExit(main())
