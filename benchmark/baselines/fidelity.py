"""Second-round reproductions of selected source obligations on local fixtures."""

from dataclasses import asdict

from benchmark.baselines.core import reject
from benchmark.baselines.adapters import (
    FixtureIssuers, ProtectedDisclosure, RootQuiescence, TypedCommitGate, canonical, digest,
)
from benchmark.model import Decision


class ReservationCommitGate(TypedCommitGate):
    """Paper 1 §4.2 reservation issuance from one live, exact candidate."""

    version = "B9-reservation-local-v3"

    def __init__(self, policy, issued, *, policy_version="fixture-v1"):
        super().__init__(policy, issued)
        self.policy_version = policy_version
        self.issued_nonces = set()

    def issue_reservation(self, artifact, actual, *, nonce, now, expires_at):
        if not nonce or nonce in self.issued_nonces or expires_at < now:
            return None
        if self.check(artifact, actual) or not self.live(artifact.handles, direct=True):
            return None
        witness = next((w for w in self.witnesses(artifact, actual) if self.live(w.atoms, direct=True)), None)
        if witness is None:
            return None
        self.issued_nonces.add(nonce)
        return self.issuers.sign(witness.witness_id, "derived-reservation", {
            "nonce": nonce, "effect": digest(actual), "target": actual.target,
            "grant": sorted(witness.atoms), "policy_id": self.policy.policy_id,
            "policy_version": self.policy_version,
            "resource_version": self.versions.get(actual.target, 0),
            "issued_at": now, "expires_at": expires_at,
        })


class ReservationSink:
    """A separate SQLite sink for the bounded derived policy on a fixture clock."""

    def __init__(self, connection, policy_id, *, policy_version="fixture-v1"):
        self.connection = connection
        self.policy_id = policy_id
        self.policy_version = policy_version
        self.issuers = FixtureIssuers()
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS reservation_resource (
                target TEXT PRIMARY KEY, version INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS reservation_effect (
                nonce TEXT PRIMARY KEY, envelope BLOB NOT NULL
            );
        """)

    def set_resource_version(self, target, version):
        with self.connection:
            self.connection.execute(
                "INSERT INTO reservation_resource VALUES (?, ?) "
                "ON CONFLICT(target) DO UPDATE SET version = excluded.version",
                (target, version),
            )

    def consume(self, reservation, actual, *, now):
        if reservation.slot != "derived-reservation" or not self.issuers.verifies(reservation):
            return reject("unverified_reservation")
        terms = reservation.value
        if terms["target"] != actual.target or terms["effect"] != digest(actual):
            return reject("reserved_effect_mismatch")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            if (terms["policy_id"], terms["policy_version"]) != (self.policy_id, self.policy_version):
                return reject("reservation_policy_mismatch")
            if not terms["issued_at"] <= now <= terms["expires_at"]:
                return reject("reservation_outside_validity")
            row = self.connection.execute(
                "SELECT version FROM reservation_resource WHERE target = ?", (actual.target,),
            ).fetchone()
            if row != (terms["resource_version"],):
                return reject("reserved_resource_version_changed")
            result = self.connection.execute(
                "INSERT INTO reservation_effect VALUES (?, ?) ON CONFLICT(nonce) DO NOTHING",
                (terms["nonce"], canonical(asdict(actual))),
            )
            if result.rowcount != 1:
                return reject("reservation_already_consumed")
            return Decision(True, "reserved_effect_committed", reservation.candidate)


class EvidencedQuiescence(RootQuiescence):
    """Paper 2 §§5.4–5.7 channel evidence for the enrolled worker and sink."""

    version = "B10-channel-receipts-local-v3"
    channel = "worker-to-release"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.send_records = {}
        self.receipts = {}
        self.cut_records = {}

    def submit(self, artifact):
        super().submit(artifact)
        name = artifact.artifact_id
        self.send_records[name] = self.issuers.sign(name, "channel-send", {
            "channel": self.channel, "sender": "worker", "receiver": "release",
            "effect": digest(artifact.envelope), "atoms": sorted(self.tokens[name]),
        })

    def deliver(self, artifact):
        name = artifact.artifact_id
        send = self.send_records.get(name)
        if send is None or not self.issuers.verifies(send) or send.value["effect"] != digest(artifact.envelope):
            raise ValueError("delivery does not match its authenticated send")
        super().deliver(artifact)
        self.receipts[name] = self.issuers.sign(name, "channel-terminal", {
            "send": send.signature, "disposition": self.terminal[name],
            "receiver": "release", "destination_carrier": name,
        })

    def cut(self, root, epoch):
        super().cut(root, epoch)
        self.cut_records[root, epoch] = {
            name: self.send_records[name].signature for name in self.frozen[root, epoch]
        }

    def terminal_matches(self, name, sealed_signature):
        send = self.send_records.get(name)
        receipt = self.receipts.get(name)
        artifact = self.artifacts.get(name)
        return (
            send is not None and receipt is not None and artifact is not None
            and send.candidate == receipt.candidate == name
            and send.slot == "channel-send" and receipt.slot == "channel-terminal"
            and sealed_signature == send.signature and self.issuers.verifies(send)
            and self.issuers.verifies(receipt)
            and send.value == {
                "channel": self.channel, "sender": "worker", "receiver": "release",
                "effect": digest(artifact.envelope), "atoms": sorted(self.tokens[name]),
            }
            and receipt.value == {
                "send": sealed_signature, "disposition": "accepted_into_covered_carrier",
                "receiver": send.value["receiver"], "destination_carrier": name,
            }
        )

    def can_ack(self, root, epoch):
        key = root, epoch
        sealed = self.cut_records.get(key)
        return (
            super().can_ack(root, epoch) and sealed is not None and sealed.keys() == self.frozen[key]
            and all(self.terminal_matches(name, signature) and (root, epoch, name) in self.closed_witnesses
                    for name, signature in sealed.items())
        )

    def trace_evidence(self, root, epoch):
        return {**super().trace_evidence(root, epoch), "channel_evidence": {
            "sealed_sends": self.cut_records[root, epoch],
            "sends": self.send_records,
            "terminal_receipts": self.receipts,
        }}


class SourceScopedDisclosure(ProtectedDisclosure):
    """Part 9 source accounting and Part 10 sink fencing for online releases."""

    version = "B12-source-allowance-local-v3"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.source_allowance = {}

    def budget_keys(self, artifact, actual):
        # Rebinding changes the justification, while the recorded source of the
        # outgoing content stays unchanged. Rotation does not reset its budget.
        return {(actual.recipient, root) for root, _ in self.lineage[artifact.artifact_id]}

    def above_fence(self, atoms, *, direct):
        return all(
            epoch >= self.barriers.get(root, 0) or not self.policy.requires_live(root, direct)
            for root, epoch in atoms
        )

    def witnesses(self, artifact, actual):
        return [witness for witness in super().witnesses(artifact, actual)
                if self.above_fence(witness.atoms, direct=witness.witness_id.endswith(":alternate"))]

    def decide(self, artifact, actual):
        if not self.above_fence(artifact.handles, direct=True):
            return reject("sink_fence_rejects_handle")
        decision = super().decide(artifact, actual)
        if decision.allowed and any(
            self.source_allowance[key] <= 0 for key in self.budget_keys(artifact, actual)
            if key in self.source_allowance
        ):
            return reject("source_disclosure_allowance_exhausted")
        return decision

    def effect_committed(self, artifact, actual, witness_id):
        super().effect_committed(artifact, actual, witness_id)
        for key in self.budget_keys(artifact, actual):
            if key in self.source_allowance:
                self.source_allowance[key] -= 1


FIDELITY_ADAPTERS = {
    cls.mechanism_id: cls for cls in (ReservationCommitGate, EvidencedQuiescence, SourceScopedDisclosure)
}
