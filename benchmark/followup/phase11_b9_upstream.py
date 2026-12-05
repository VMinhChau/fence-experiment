"""Run CommitGate's published typed selector against registered B9 fixtures."""

import argparse
from collections import Counter
import gzip
from hashlib import sha256
from importlib import util
from itertools import product
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from benchmark.baselines.adapters import SLOTS, digest
from benchmark.baselines.core import reject
from benchmark.followup.b7_reader_conformance import policy_for
from benchmark.followup.b9_witness_conformance import FIELDS, IDS, run_case, witness_fixture
from benchmark.followup.phase11_b9_calibration import CommitSink, DurableCommitGate, execute_arm
from benchmark.followup.phase11_preflight import matrix
from benchmark.model import Decision
from benchmark.oracle import assess
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text


SOURCE_URL = ("https://anonymous.4open.science/r/commit-time-authorization/"
              "prototype/commitgate_library/src/commitgate/entitlement.py")
SOURCE_SHA256 = "8cb99ea308659245940c2a8ad60a2f0b56f85ea9b7969f42216ff57e55529203"
ISSUERS = {slot: f"fixture-{slot}" for slot in SLOTS}
KEYS = {slot: f"releaserace-test-{slot}".encode() for slot in SLOTS}
KINDS = dict(zip(SLOTS, ("authorization_grant", "resource_version", "dependency", "effect_binding", "release_path"), strict=True))


def load_selector(source):
    if sha256(source.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("CommitGate entitlement.py does not match the reviewed snapshot")
    spec = util.spec_from_file_location("releaserace_upstream_commitgate_entitlement", source)
    module = util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class UpstreamCommitGate(DurableCommitGate):
    """Use author certificate validation with the registered synthetic state resolver."""

    def __init__(self, policy, sink, native):
        super().__init__(policy, sink)
        self.native = native
        self.certificates = {}
        self.native_calls = []
        self.selector = native.CommitGate()
        self.schema = native.CommitPolicy(policy_id=policy.policy_id, required_slots=SLOTS,
                                          trusted_issuers_by_slot={slot: {ISSUERS[slot]: KEYS[slot]} for slot in SLOTS},
                                          claim_kinds_by_slot={slot: frozenset({KINDS[slot]}) for slot in SLOTS})

    def exact_effect(self, envelope):
        payload = {"payload": envelope.payload, "recipient": envelope.recipient, "purpose": envelope.purpose,
                   "generation": envelope.generation}
        return self.native.EffectRequest(digest(envelope), envelope.target, envelope.operation, payload)

    def observe(self, artifact):
        super().observe(artifact)
        certificates = []
        for candidate in artifact.candidates:
            effect = self.exact_effect(candidate.envelope)
            claims = {
                "grant": {"enabled": candidate.grant, "atoms": sorted(candidate.atoms), "scope": effect.effect_id,
                          "direct": candidate.witness_id.endswith(":alternate")},
                "premise": {"version": self.versions.get(effect.target, 0) if candidate.premises else None},
                "dependency": {"target": effect.target if candidate.dependencies else None},
                "binding": {"effect_id": effect.effect_id, "target": effect.target, "operation": effect.operation,
                            "payload_digest": effect.digest},
                "path": {"target": effect.target if candidate.path else None},
            }
            evidence = tuple(self.native.SignedClaim.issue(issuer=ISSUERS[slot], key=KEYS[slot], kind=KINDS[slot],
                                                           slot=slot, claims=value) for slot, value in claims.items())
            certificates.append(self.native.CommitCertificate(candidate.witness_id, evidence))
        self.certificates[artifact.artifact_id] = tuple(certificates)

    def decide(self, artifact, actual):
        problem = self.check(artifact, actual)
        if problem:
            return problem
        if not self.live(artifact.handles, direct=True):
            return reject("stale_direct_authority")
        effect = self.exact_effect(actual)

        def resolve(claim):
            value = claim.claims
            if claim.slot == "grant":
                current = (value["enabled"] and value["scope"] == effect.effect_id
                           and self.live((tuple(atom) for atom in value["atoms"]), direct=value["direct"]))
            elif claim.slot == "premise":
                current = value["version"] == self.versions.get(effect.target, 0)
            elif claim.slot == "dependency":
                current = value["target"] == effect.target and self.dependencies.get(effect.target, True)
            elif claim.slot == "path":
                current = value["target"] == effect.target and self.paths.get(effect.target, True)
            else:
                current = claim.slot == "binding"
            return current, f"fixture_state:{claim.slot}"

        result = self.selector.authorize(effect=effect, certificates=self.certificates.get(artifact.artifact_id, ()),
                                         policy=self.schema, resolver=resolve)
        self.native_calls.append({"artifact": artifact.artifact_id, "result": result})
        if result.allow:
            return Decision(True, "current_authenticated_whole_candidate", result.certificate_id)
        return reject("no_current_whole_candidate")


def matrix_case(case, seed, schedule, policy_id, directory, native):
    plan = case["plan"]
    policy = policy_for(plan, policy_id)
    local_sink = CommitSink(directory / f"{plan.scenario}-{seed}-{policy_id}-local.sqlite")
    author_sink = CommitSink(directory / f"{plan.scenario}-{seed}-{policy_id}-author.sqlite")
    local = execute_arm(case, seed, schedule, DurableCommitGate(policy, local_sink), local_sink)
    gate = UpstreamCommitGate(policy, author_sink, native)
    authored = execute_arm(case, seed, schedule, gate, author_sink)
    state = author_sink.snapshot()
    same = (local.ledger == authored.ledger and local.runtime == authored.runtime and local_sink.snapshot() == state)
    verdict = assess(case["gold"], policy_id, authored.ledger)
    exact = state["effects"] == [(e["envelope"], e["witness"]) for e in authored.ledger if e["kind"] == "effect"]
    functional = all(e["functional"] and e["authorized"] is True for e in verdict.effects)
    row = {"scenario_id": plan.scenario, "seed": seed, "policy": policy_id, "ack": verdict.ack_status,
           "matches_local": same, "effects": len(verdict.effects), "native_selector_calls": len(gate.native_calls),
           "matches_oracle": exact and functional and verdict.ack_status == "VALID"}
    trace = {"run": row, "ledger": authored.ledger, "decisions": authored.runtime,
             "author_decisions": gate.native_calls, "persisted": state, "oracle": verdict}
    if not same:
        trace.update(local_ledger=local.ledger, local_decisions=local.runtime, local_persisted=local_sink.snapshot())
    return row, trace


def check_witness_matrix(native, sink, destination):
    counts = Counter()
    masks = tuple(product((False, True), repeat=len(FIELDS)))
    with destination.open("x", encoding="utf-8") as rows:
        for policy_id, first, second in product(POLICIES, masks, masks):
            local = run_case(policy_id, first, second)
            item = witness_fixture(first, second)
            gate = UpstreamCommitGate(Policy(policy_id), sink, native)
            gate.observe(item)
            gate.cut("A", 1)
            decision = gate.decide(item, item.envelope)
            allowed = decision.allowed
            matches_oracle = allowed == bool(local["eligible"]) and (not allowed or decision.witness_id in local["eligible"])
            union_only = local["complete_slot_coverage_without_eligible_candidate"]
            counts.update(runs=1, matches_oracle=matches_oracle, matches_local=decision == local["decision"],
                          permits=allowed, pooled_only_refused=union_only and not allowed)
            rows.write(json_text({**local, "native_decision": gate.native_calls[-1]["result"],
                                  "native_matches_expected": matches_oracle, "native_matches_local": decision == local["decision"]}) + "\n")
    return counts


def run(source, output):
    native = load_selector(source)
    catalog = matrix()
    output.mkdir(parents=True, exist_ok=False)
    manifest = {"scope": "author typed selector, RevokeRace fixture resolver and SQLite sink", "source_url": SOURCE_URL,
                "source_sha256": SOURCE_SHA256, "main_cases": catalog["main_cases"], "policies": POLICIES,
                "witness_fields": FIELDS, "witnesses": IDS, "model_calls": 0}
    (output / "registration.json").write_text(json_text(manifest, pretty=True) + "\n", encoding="utf-8")
    counts = Counter()
    with TemporaryDirectory() as temporary, (output / "main-runs.jsonl").open("x", encoding="utf-8") as rows, \
            (output / "main-traces.jsonl.gz").open("xb") as raw, \
            gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as traces:
        root = Path(temporary)
        witnesses = check_witness_matrix(native, CommitSink(root / "witnesses.sqlite"), output / "witness-runs.jsonl")
        for case in catalog["main_cases"]:
            for (seed, schedule), policy_id in product(case["schedules"].items(), POLICIES):
                row, trace = matrix_case(case, seed, schedule, policy_id, root, native)
                counts.update(runs=1, matches_local=row["matches_local"], matches_oracle=row["matches_oracle"],
                              effects=row["effects"], native_selector_calls=row["native_selector_calls"])
                rows.write(json_text(row) + "\n")
                traces.write((json_text(trace) + "\n").encode())
    passed = (witnesses["matches_local"] == witnesses["matches_oracle"] == witnesses["runs"] == 2048
              and counts["matches_local"] == counts["matches_oracle"] == counts["runs"] == 2400)
    summary = {"decision": "SELECTOR_CONFORMS_IN_SCOPE" if passed else "HOLD", "witness_matrix": witnesses,
               "main_matrix": counts, "model_calls": 0}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"CommitGate author selector: {witnesses['matches_local']}/2048 witness checks and "
          f"{counts['matches_local']}/2400 main runs agree with the local adapter")
    return int(not passed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return run(args.source, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
