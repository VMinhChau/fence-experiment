from contextlib import closing
from dataclasses import asdict, replace
from pathlib import Path
import json
import sqlite3
import tempfile
import unittest

from benchmark.baselines import ADAPTERS
from benchmark.baselines.fidelity import (
    EvidencedQuiescence, ReservationCommitGate, ReservationSink, SourceScopedDisclosure,
)
from benchmark.model import Artifact, Envelope, Justification
from benchmark.policies import Policy
from benchmark.scenarios import A, B, INITIAL, NEXT, PLANS
from benchmark.scheduler import Service


def artifact(name, *sources, parents=(), alternate=()):
    envelope = Envelope("publish", name, f"synthetic:{name}")
    reads = frozenset(sources)
    witnesses = (Justification(f"{name}:original", envelope, reads),)
    if alternate:
        witnesses += (Justification(f"{name}:alternate", envelope, frozenset(alternate)),)
    return Artifact(name, envelope, "queue", "worker", parents, reads, candidates=witnesses)


class BaselineFidelityChecks(unittest.TestCase):
    def test_paper1_bounded_authority_is_distinct_from_immediate_revocation(self):
        item = artifact("reserved", A)
        gate = ReservationCommitGate(Policy("P1"), INITIAL)
        gate.observe(item)
        reservation = gate.issue_reservation(item, item.envelope, nonce="once", now=10, expires_at=12)
        self.assertIsNotNone(reservation)
        self.assertIsNone(gate.issue_reservation(item, item.envelope, nonce="once", now=10, expires_at=12))
        gate.cut("A", 1)
        self.assertFalse(gate.decide(item, item.envelope).allowed)
        self.assertIsNone(gate.issue_reservation(item, item.envelope, nonce="after-cut", now=11, expires_at=12))
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "sink.sqlite"
            with closing(sqlite3.connect(database)) as connection:
                sink = ReservationSink(connection, "P1")
                sink.set_resource_version(item.envelope.target, 0)
                self.assertTrue(sink.consume(reservation, item.envelope, now=12).allowed)
            with closing(sqlite3.connect(database)) as connection:
                sink = ReservationSink(connection, "P1")
                self.assertEqual(sink.consume(reservation, item.envelope, now=12).reason,
                                 "reservation_already_consumed")
                writes = connection.execute("SELECT nonce, envelope FROM reservation_effect").fetchall()
                self.assertEqual([(nonce, json.loads(effect)) for nonce, effect in writes],
                                 [("once", asdict(item.envelope))])

    def test_paper1_checks_binding_expiry_sink_policy_and_current_resource(self):
        item = artifact("reserved", A)
        gate = ReservationCommitGate(Policy("P1"), INITIAL)
        gate.observe(item)
        reservation = gate.issue_reservation(item, item.envelope, nonce="once", now=10, expires_at=12)
        connection = sqlite3.connect(":memory:")
        self.addCleanup(connection.close)
        sink = ReservationSink(connection, "P1", policy_version="fixture-v2")
        self.assertEqual(sink.consume(reservation, item.envelope, now=11).reason,
                         "reservation_policy_mismatch")
        sink = ReservationSink(connection, "P1")
        sink.set_resource_version(item.envelope.target, 1)
        self.assertEqual(sink.consume(reservation, item.envelope, now=11).reason,
                         "reserved_resource_version_changed")
        changed = replace(item.envelope, payload="different")
        self.assertEqual(sink.consume(reservation, changed, now=11).reason, "reserved_effect_mismatch")
        self.assertEqual(sink.consume(reservation, item.envelope, now=13).reason,
                         "reservation_outside_validity")
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM reservation_effect").fetchone(), (0,))

    def test_paper1_historical_use_permission_does_not_issue_a_new_reservation(self):
        item = artifact("continued", A)
        gate = ReservationCommitGate(Policy("P2", frozenset({"A"})), INITIAL)
        gate.observe(item)
        gate.cut("A", 1)
        self.assertTrue(gate.decide(item, item.envelope).allowed)
        self.assertIsNone(gate.issue_reservation(item, item.envelope, nonce="after-cut", now=11, expires_at=12))

    def test_paper2_authenticates_matching_terminal_channel_receipts(self):
        item = artifact("queued", A)
        gate = EvidencedQuiescence(Policy("P1"), INITIAL)
        gate.observe(item)
        gate.submit(item)
        gate.cut("A", 1)
        gate.install_barrier("A", 1)
        gate.account_channel((item.artifact_id,), known=True)
        self.assertFalse(gate.can_ack("A", 1))
        gate.deliver(item)
        gate.account_channel((), known=True)
        receipt = gate.receipts.pop(item.artifact_id)
        self.assertFalse(gate.can_ack("A", 1))
        other_value = dict(receipt.value, destination_carrier="different")
        gate.receipts[item.artifact_id] = gate.issuers.sign(receipt.candidate, receipt.slot, other_value)
        self.assertFalse(gate.can_ack("A", 1))
        gate.receipts[item.artifact_id] = receipt
        self.assertTrue(gate.can_ack("A", 1))

    def test_paper2_refuses_delivery_of_a_different_effect_under_the_same_token(self):
        item = artifact("queued", A)
        gate = EvidencedQuiescence(Policy("P1"), INITIAL)
        gate.observe(item)
        gate.submit(item)
        with self.assertRaisesRegex(ValueError, "authenticated send"):
            gate.deliver(replace(item, envelope=replace(item.envelope, payload="different")))
        self.assertEqual(gate.receipts, {})

    def test_part9_charges_original_source_through_parent_even_after_rebind(self):
        parent = artifact("original-parent", A)
        target = artifact("derived", B, parents=(parent.artifact_id,), alternate=(B,))
        sibling = artifact("independent", B)
        new_epoch = artifact("rotated", NEXT)
        gate = SourceScopedDisclosure(Policy("P1"), INITIAL)
        for item in (parent, target, sibling):
            gate.observe(item)
        recipient = target.envelope.recipient
        gate.source_allowance.update({(recipient, "A"): 1, (recipient, "B"): 2})
        gate.cut("A", 1)
        gate.install_barrier("A", 1)
        decision = gate.decide(target, target.envelope)
        self.assertEqual(decision.witness_id, "derived:alternate")
        gate.effect_committed(target, target.envelope, decision.witness_id)
        self.assertEqual(gate.source_allowance, {(recipient, "A"): 0, (recipient, "B"): 1})
        self.assertTrue(gate.decide(sibling, sibling.envelope).allowed)
        gate.grant(NEXT)
        gate.observe(new_epoch)
        self.assertEqual(gate.decide(new_epoch, new_epoch.envelope).reason,
                         "source_disclosure_allowance_exhausted")

    def test_part10_sink_fence_is_checked_even_with_a_stale_source_view(self):
        target = artifact("target", A, alternate=(B,))
        gate = SourceScopedDisclosure(Policy("P1"), INITIAL)
        gate.observe(target)
        self.assertEqual(gate.decide(target, target.envelope).witness_id, "target:original")
        gate.install_barrier("A", 1)
        self.assertEqual(gate.decide(target, target.envelope).witness_id, "target:alternate")
        self.assertFalse(gate.decide(replace(target, handles=frozenset({A})), target.envelope).allowed)

    def test_primary_scheduler_debits_source_budget_only_after_commit(self):
        gate = ADAPTERS["ietf"](Policy("P1"), INITIAL)
        service = Service(PLANS[0], gate)
        first, second = artifact("first", A), artifact("second", A)
        for item in (first, second):
            gate.observe(item)
        key = first.envelope.recipient, "A"
        gate.source_allowance[key] = 1
        self.assertTrue(service.commit("first", first))
        self.assertEqual(gate.source_allowance[key], 0)
        self.assertFalse(service.commit("second", second))
        self.assertEqual(gate.source_allowance[key], 0)
        self.assertEqual(set(service.effects), {first.envelope.target})
