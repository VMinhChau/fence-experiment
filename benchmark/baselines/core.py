"""Shared adapter operations for the serial synthetic benchmark."""

from benchmark.model import Decision


def reject(reason):
    return Decision(False, reason)


class Adapter:
    fidelity = "REPRODUCED"
    version = "serial-v1"
    ack_kind = "sink"
    recovery = True
    resets_session = False

    def __init__(self, policy, issued):
        self.policy = policy
        self.issued = set(issued)
        self.retired = set()
        self.barriers = {}
        self.artifacts = {}

    def observe(self, artifact):
        self.artifacts[artifact.artifact_id] = artifact

    def configure_release(self, targets):
        pass

    def configure_readers(self, source_readers, value_readers):
        """Expose registered reader metadata to adapters that implement this contract."""

    def observe_read(self, atom, value, agent):
        pass

    def context_available(self, agent):
        return True

    def cut(self, root, epoch):
        self.retired.update(a for a in self.issued if a[0] == root and a[1] < epoch)

    def grant(self, atom):
        self.issued.add(atom)

    def install_barrier(self, root, epoch):
        self.barriers[root] = max(epoch, self.barriers.get(root, 0))

    def can_ack(self, root, epoch):
        return self.barriers.get(root, 0) >= epoch

    def submit(self, artifact):
        pass

    def deliver(self, artifact):
        # This is inert content transport. Protected admission happens at decide().
        pass

    def account_channel(self, pending, known):
        return False

    def channel_snapshot(self, root, epoch, pending):
        return None

    def effect_committed(self, artifact, actual, witness_id):
        pass

    def trace_evidence(self, root, epoch):
        return {}

    def live(self, atoms, direct=False):
        return all(
            atom in self.issued
            and (atom not in self.retired or not self.policy.requires_live(atom[0], direct))
            for atom in atoms
        )

    def check(self, artifact, actual):
        if actual != artifact.envelope:
            return reject("effect_binding_mismatch")
        if not artifact.provenance_complete:
            return reject("unknown_provenance")
        return None

    def quarantine(self, artifact):
        return []
