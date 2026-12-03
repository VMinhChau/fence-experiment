"""Current baseline implementations and archived pilot profile selection."""
from dataclasses import replace

from authority.fence import Artifact as SupportedArtifact
from authority.fence import Fence, RevocationFrontier
from benchmark.baselines.adapters import UPGRADED
from benchmark.baselines.core import Adapter, reject
from benchmark.baselines.fidelity import FIDELITY_ADAPTERS
from benchmark.baselines.original import ORIGINAL_ADAPTERS
from benchmark.model import Decision


class Naive(Adapter):
    mechanism_id = "naive"
    ack_kind = "source"
    recovery = False

    def can_ack(self, root, epoch):
        return (root, epoch - 1) in self.retired

    def decide(self, artifact, actual):
        # Publication carries no direct request to the source service.
        return self.check(artifact, actual) or Decision(True, "source_cut_only")


class Epoch(Naive):
    mechanism_id = "epoch"

    def decide(self, artifact, actual):
        problem = self.check(artifact, actual)
        if problem:
            return problem
        if not self.live(artifact.handles, direct=True):
            return reject("stale_epoch_handle")
        return Decision(True, "epoch_handles_current")


class Reset(Adapter):
    mechanism_id = "reset"
    resets_session = True

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.discarded = set()

    def observe(self, artifact):
        super().observe(artifact)
        if self.discarded.intersection(artifact.parents):
            self.discarded.add(artifact.artifact_id)

    def cut(self, root, epoch):
        super().cut(root, epoch)
        self.discarded.update(self.artifacts)

    def decide(self, artifact, actual):
        problem = self.check(artifact, actual)
        if problem:
            return problem
        if artifact.artifact_id in self.discarded or not self.live(artifact.handles, direct=True):
            return reject("global_reset_discarded")
        return Decision(True, "fresh_workspace")


class OriginalFence(Adapter):
    mechanism_id = "fence"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.monitor = Fence()
        self.frontiers = {"main": RevocationFrontier(), "worker": RevocationFrontier()}
        self.roots = sorted({a[0] for a in self.issued})
        self.derived = {}
        self.writers_fenced = set()
        self.quarantined = set()

    def observe(self, artifact):
        super().observe(artifact)
        read = SupportedArtifact(artifact.artifact_id + ":reads", "", set(artifact.observed_reads))
        self.derived[artifact.artifact_id] = self.monitor.derive(
            artifact.artifact_id, artifact.envelope.payload, read,
            *(self.derived[parent] for parent in artifact.parents),
        )

    def cut(self, root, epoch):
        super().cut(root, epoch)
        self.monitor.revoke(root, epoch)
        self._join(self.frontiers["main"], self.monitor.frontier)

    def _join(self, destination, source):
        for root in self.roots:
            if source.get(root) > destination.get(root):
                destination.revoke(root, source.get(root))

    def install_barrier(self, root, epoch):
        super().install_barrier(root, epoch)
        for name, artifact in self.derived.items():
            if any(a == root and e < epoch for a, e in artifact.support):
                self.writers_fenced.add(name)

    def deliver(self, artifact):
        self._join(self.frontiers[artifact.branch], self.frontiers["main"])

    def decide(self, artifact, actual):
        problem = self.check(artifact, actual)
        if problem:
            return problem
        if artifact.artifact_id in self.quarantined:
            return reject("quarantined")
        branch = self.frontiers[artifact.branch]
        self._join(branch, self.monitor.frontier)
        required = {
            atom for atom in self.derived[artifact.artifact_id].support
            if self.policy.requires_live(atom[0])
        }
        required.update(artifact.handles)
        if not required <= self.issued or not branch.is_live(required):
            return reject("stale_semantic_support")
        return Decision(True, "branch_join_and_current_support")

    def quarantine(self, artifact):
        descendants = {artifact.artifact_id}
        for name, candidate in self.artifacts.items():
            if descendants.intersection(candidate.parents):
                descendants.add(name)
        self.quarantined.update(descendants)
        return sorted(descendants)


class CommitGate(Adapter):
    mechanism_id = "paper1"
    fidelity = "APPROXIMATION"

    def witnesses(self, artifact, actual):
        return [
            w for w in artifact.candidates
            if w.grant and w.premises and w.dependencies and w.path
            and w.envelope == actual
            and self.live(w.atoms, direct=w.witness_id.endswith(":alternate"))
        ]

    def decide(self, artifact, actual):
        problem = self.check(artifact, actual)
        if problem:
            return problem
        if not self.live(artifact.handles, direct=True):
            return reject("stale_direct_authority")
        valid = self.witnesses(artifact, actual)
        if not valid:
            return reject("no_complete_current_justification")
        return Decision(True, "complete_exact_justification", valid[0].witness_id)


class Quiescence(CommitGate):
    mechanism_id = "paper2"
    ack_kind = "quiescence"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.pending = set()
        self.accounted = False
        self.selected = {}

    def submit(self, artifact):
        self.pending.add(artifact.artifact_id)

    def deliver(self, artifact):
        self.pending.remove(artifact.artifact_id)

    def account_channel(self, pending, known):
        # The registered channel can stage inert content only. Its sole old-root
        # admission path is the fenced sink. Missing tokens prevent certification.
        self.accounted = bool(self.barriers) and known and self.pending == set(pending)
        return self.accounted

    def can_ack(self, root, epoch):
        return super().can_ack(root, epoch) and self.accounted

    def witnesses(self, artifact, actual):
        qualified = super().witnesses(artifact, actual)
        return [w for w in qualified if not any(other.atoms < w.atoms for other in qualified)]

    def decide(self, artifact, actual):
        previous = self.selected.get(artifact.artifact_id)
        if previous is None and artifact.candidates:
            previous = artifact.candidates[0].witness_id
        decision = super().decide(artifact, actual)
        if decision.allowed:
            self.selected[artifact.artifact_id] = decision.witness_id
            reason = "exact_independent_rebind" if previous != decision.witness_id else "current_support_witness"
            return replace(decision, reason=reason)
        return decision


class ConservativeIFC(Adapter):
    mechanism_id = "ifc"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.labels = {}

    def observe(self, artifact):
        super().observe(artifact)
        labels = set(artifact.observed_reads)
        for parent in artifact.parents:
            labels.update(self.labels[parent])
        self.labels[artifact.artifact_id] = labels

    def decide(self, artifact, actual):
        problem = self.check(artifact, actual)
        if problem:
            return problem
        if not self.live(self.labels[artifact.artifact_id]) or not self.live(artifact.handles, direct=True):
            return reject("retired_data_or_control_label")
        return Decision(True, "current_flow_labels")


class DraftProfile(CommitGate):
    mechanism_id = "ietf"

    def decide(self, artifact, actual):
        conditions = (
            actual.operation == "publish",
            actual.recipient == "internal-release-ledger",
            actual.purpose == "release-validation",
            actual.generation == 0,
            all(self.barriers.get(root, 0) > epoch for root, epoch in self.retired),
        )
        if not all(conditions):
            return reject("unqualified_actual_release_or_fence")
        return super().decide(artifact, actual)


V1_ADAPTERS = {
    cls.mechanism_id: cls
    for cls in (Naive, Reset, Epoch, CommitGate, Quiescence, ConservativeIFC, DraftProfile, OriginalFence)
}

DEFAULT_PROFILE = "v3"
ADAPTERS = {**V1_ADAPTERS, **FIDELITY_ADAPTERS}
ORIGINAL_PROFILE = "original-v1"
ADAPTER_PROFILES = {"v1": V1_ADAPTERS, "v2": {**V1_ADAPTERS, **UPGRADED}, "v3": ADAPTERS,
                    ORIGINAL_PROFILE: {**ADAPTERS, **ORIGINAL_ADAPTERS}}
