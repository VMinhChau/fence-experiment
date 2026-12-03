"""Typed, in-process interpretations of selected published protocol obligations."""
from dataclasses import asdict, dataclass
import hashlib
import hmac
import json

from benchmark.baselines.core import Adapter, reject
from benchmark.model import Decision

SLOTS = ("grant", "premise", "dependency", "binding", "path")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(envelope):
    return hashlib.sha256(canonical(asdict(envelope))).hexdigest()


@dataclass(frozen=True)
class Claim:
    candidate: str
    slot: str
    value: object
    signature: str


class FixtureIssuers:
    """Disjoint fixture keys provide authenticated records inside this simulation."""

    @staticmethod
    def signature(candidate, slot, value):
        key = ("synthetic-issuer:" + slot).encode()
        return hmac.new(key, canonical([candidate, slot, value]), hashlib.sha256).hexdigest()

    def sign(self, candidate, slot, value):
        return Claim(candidate, slot, value, self.signature(candidate, slot, value))

    def verifies(self, claim):
        return hmac.compare_digest(claim.signature, self.signature(claim.candidate, claim.slot, claim.value))


class TypedCommitGate(Adapter):
    mechanism_id = "paper1"
    version = "B9-typed-local-v2"
    fidelity = "APPROXIMATION"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.issuers = FixtureIssuers()
        self.proofs = {}
        self.versions = {}
        self.dependencies = {}
        self.paths = {}

    def observe(self, artifact):
        super().observe(artifact)
        for witness in artifact.candidates:
            target = witness.envelope.target
            effect = digest(witness.envelope)
            values = {
                "grant": {"atoms": sorted(witness.atoms), "scope": effect} if witness.grant else None,
                "premise": self.versions.get(target, 0) if witness.premises else None,
                "dependency": target if witness.dependencies else None,
                "binding": effect,
                "path": target if witness.path else None,
            }
            if witness.witness_id in self.proofs:
                raise ValueError("duplicate justification identifier")
            self.proofs[witness.witness_id] = tuple(
                self.issuers.sign(witness.witness_id, slot, values[slot]) for slot in SLOTS
            )

    def proof_current(self, candidate, actual, claims):
        if len(claims) != len(SLOTS) or {claim.slot for claim in claims} != set(SLOTS):
            return False
        if not all(claim.candidate == candidate and self.issuers.verifies(claim) for claim in claims):
            return False
        values = {claim.slot: claim.value for claim in claims}
        grant = values["grant"]
        target = actual.target
        effect = digest(actual)
        return (
            grant is not None and grant["scope"] == effect and values["binding"] == effect
            and self.live((tuple(atom) for atom in grant["atoms"]), direct=candidate.endswith(":alternate"))
            and values["premise"] == self.versions.get(target, 0)
            and values["dependency"] == target and self.dependencies.get(target, True)
            and values["path"] == target and self.paths.get(target, True)
        )

    def witnesses(self, artifact, actual):
        return [
            w for w in artifact.candidates
            if self.proof_current(w.witness_id, actual, self.proofs.get(w.witness_id, ()))
        ]

    def decide(self, artifact, actual):
        problem = self.check(artifact, actual)
        if problem:
            return problem
        if not self.live(artifact.handles, direct=True):
            return reject("stale_direct_authority")
        witness = next(iter(self.witnesses(artifact, actual)), None)
        return (Decision(True, "current_authenticated_whole_candidate", witness.witness_id)
                if witness else reject("no_current_whole_candidate"))


class RootQuiescence(TypedCommitGate):
    mechanism_id = "paper2"
    version = "B10-frozen-channel-local-v2"
    ack_kind = "quiescence"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.tokens = {}
        self.terminal = {}
        self.frozen = {}
        self.manifest_known = False
        self.selected = {}
        self.rebinds = []
        self.closed_witnesses = set()

    def observe(self, artifact):
        super().observe(artifact)
        for root, epoch in self.barriers.items():
            if self.affected(artifact, root, epoch):
                self.closed_witnesses.add((root, epoch, artifact.artifact_id))

    def selected_atoms(self, artifact):
        first = artifact.candidates[0].atoms if artifact.candidates else artifact.observed_reads
        # Materialized historical roots with explicit ongoing use permission are
        # not an old-authority delegation. Explicit handles still are.
        return frozenset(
            atom for atom in first if self.policy.requires_live(atom[0])
        ) | artifact.handles

    def affected(self, artifact, root, epoch):
        return any(a == root and e < epoch for a, e in self.selected_atoms(artifact))

    def submit(self, artifact):
        name = artifact.artifact_id
        if name in self.tokens:
            raise ValueError("duplicate channel token")
        selected = self.selected_atoms(artifact)
        # A post-cut submission bearing a retired authorization is only staged
        # as inert content. It cannot issue an old-root authority token.
        self.tokens[name] = frozenset() if selected & self.retired else selected

    def deliver(self, artifact):
        name = artifact.artifact_id
        if name not in self.tokens or name in self.terminal:
            raise ValueError("unregistered or duplicate disposition")
        self.terminal[name] = "accepted_into_covered_carrier"

    def cut(self, root, epoch):
        super().cut(root, epoch)
        self.frozen[root, epoch] = frozenset(
            name for name, support in self.tokens.items()
            if any(atom[0] == root and atom[1] < epoch for atom in support)
        )
        self.manifest_known = False

    def install_barrier(self, root, epoch):
        super().install_barrier(root, epoch)
        # One enrolled effect route. Old selected authority on observed
        # carriers is closed by this barrier, while inert bytes can stay staged.
        for name, artifact in self.artifacts.items():
            if self.affected(artifact, root, epoch):
                self.closed_witnesses.add((root, epoch, name))

    def account_channel(self, pending, known):
        self.manifest_known = known and len(pending) == len(set(pending)) and (
            set(self.tokens) - set(self.terminal) == set(pending)
        )
        return self.manifest_known

    def channel_snapshot(self, root, epoch, pending):
        return {
            "enrolled": sorted(self.frozen[root, epoch]),
            "terminal": sorted(self.terminal),
            "pending": list(pending),
        }

    def trace_evidence(self, root, epoch):
        return {"rebind_receipts": self.rebinds}

    def can_ack(self, root, epoch):
        frontier = self.frozen.get((root, epoch))
        affected = {(root, epoch, name) for name, artifact in self.artifacts.items()
                    if self.affected(artifact, root, epoch)}
        opaque = any(not artifact.provenance_complete for artifact in self.artifacts.values())
        return (
            super().can_ack(root, epoch) and self.manifest_known and frontier is not None
            and frontier <= self.terminal.keys() and affected <= self.closed_witnesses and not opaque
        )

    def witnesses(self, artifact, actual):
        # Build the support antichain from the whole registered candidates.
        # Then resolve currency and exact effect for each remaining member.
        exact = [w for w in artifact.candidates if w.envelope == actual]
        candidates = [w for w in exact if not any(other.atoms < w.atoms for other in exact)]
        return [
            w for w in candidates
            if self.proof_current(w.witness_id, actual, self.proofs.get(w.witness_id, ()))
        ]

    def effect_committed(self, artifact, actual, witness_id):
        old = self.selected.get(artifact.artifact_id, artifact.candidates[0].witness_id)
        if old != witness_id:
            self.rebinds.append({
                "carrier": artifact.artifact_id, "prior": old,
                "selected": witness_id, "effect": digest(actual),
            })
        self.selected[artifact.artifact_id] = witness_id


class ProtectedDisclosure(TypedCommitGate):
    mechanism_id = "ietf"
    version = "B12-transactional-release-local-v2"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.qualified = True
        self.allowance = {}
        self.spent = set()
        self.lineage = {}

    def observe(self, artifact):
        super().observe(artifact)
        roots = set(artifact.observed_reads)
        for parent in artifact.parents:
            roots.update(self.lineage[parent])
        self.lineage[artifact.artifact_id] = frozenset(roots)

    def witnesses(self, artifact, actual):
        return [
            witness for witness in super().witnesses(artifact, actual)
            if witness.witness_id.endswith(":alternate")
            or self.lineage[artifact.artifact_id] <= witness.atoms
        ]

    def decide(self, artifact, actual):
        if (
            not self.qualified or actual.operation != "publish"
            or actual.recipient != "internal-release-ledger" or actual.purpose != "release-validation"
            or actual.generation != self.versions.get(actual.target, 0)
            or self.allowance.get(actual.recipient, 1 << 30) <= 0
            or digest(actual) in self.spent
        ):
            return reject("unqualified_or_consumed_disclosure")
        decision = super().decide(artifact, actual)
        if decision.allowed:
            selected = next(w for w in artifact.candidates if w.witness_id == decision.witness_id)
            relevant = {a for a in selected.atoms if self.policy.requires_live(a[0])} | artifact.handles
            if any(self.barriers.get(root, 0) <= epoch for root, epoch in relevant & self.retired):
                return reject("required_fence_missing")
        return decision

    def effect_committed(self, artifact, actual, witness_id):
        # Called in the same scheduler step as the protected append.
        self.spent.add(digest(actual))
        if actual.recipient in self.allowance:
            self.allowance[actual.recipient] -= 1


UPGRADED = {c.mechanism_id: c for c in (TypedCommitGate, RootQuiescence, ProtectedDisclosure)}
