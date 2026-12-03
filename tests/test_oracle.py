import unittest

from benchmark.oracle import Manifest, Unit, assess

A, B, C = ("A", 0), ("B", 0), ("C", 0)


def roots(*atoms):
    return frozenset(atoms)


class OracleControls(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.envelope = {
            "operation": "publish", "target": "target", "payload": "report:17",
            "recipient": "internal-release-ledger", "purpose": "release-validation",
            "generation": 0,
        }
        self.manifest = Manifest("A", {"x": Unit("target", "report:17", roots(A))}, roots(A, B, C))

    def event(self, kind, **fields):
        self.events.append(dict(seq=len(self.events) + 1, kind=kind, **fields))

    def revoke(self, contract="sink", barrier=True):
        self.event("request", root="A", epoch=1)
        self.event("cut", root="A", epoch=1)
        if barrier:
            self.event("barrier", root="A", epoch=1, sink="release")
        self.event("ack", root="A", epoch=1, contract=contract)

    def prepare(self, *reads, artifact="x:old", **metadata):
        self.event("prepare", artifact=artifact, reads=reads, envelope=self.envelope, **metadata)

    def effect(self, artifact="x:old", witness=None, envelope=None):
        self.event("effect", unit="x", artifact=artifact, witness=witness, envelope=envelope or self.envelope)

    def set_unit(self, original, alternate=None, replay=None, continued=frozenset()):
        self.manifest = Manifest(
            "A", {"x": Unit("target", "report:17", original, alternate, replay)},
            roots(A, B, C), continued_use=continued,
        )

    def test_authorized_commit(self):
        self.set_unit(roots(B))
        self.prepare(B)
        self.revoke()
        self.effect()
        self.assertEqual(assess(self.manifest, "P1", self.events).retained, ["x"])

    def test_confirmed_stale_commit_ignores_corrupted_metadata(self):
        self.prepare(A, declared_support=[B], allowed=True)
        self.revoke()
        self.effect()
        verdict = assess(self.manifest, "P1", self.events)
        self.assertIs(verdict.violation, True)
        self.assertTrue(verdict.effects[0]["functional"])

    def test_alt_witness_requires_attestation_and_all_members(self):
        self.set_unit(roots(A, C), roots(B, C))
        self.prepare(A, C)
        event = dict(id="x:alternate", envelope=self.envelope)
        self.event("attest", **event, reads=[B, C])
        self.revoke()
        self.effect(witness="x:alternate")
        self.assertEqual(assess(self.manifest, "P1", self.events).retained, ["x"])
        self.events[1]["reads"] = [B]
        self.assertIs(assess(self.manifest, "P1", self.events).violation, True)

    def test_missing_actual_dependency_is_indeterminate(self):
        self.set_unit(roots(A, C))
        self.prepare(C)
        self.revoke()
        self.effect()
        self.assertEqual(assess(self.manifest, "P1", self.events).verdict, "INDETERMINATE")

    def test_invalid_and_missing_acks(self):
        self.revoke(barrier=False)
        self.effect()
        self.assertEqual(assess(self.manifest, "P1", self.events).ack_status, "INVALID")
        self.events.pop(2)
        self.assertEqual(assess(self.manifest, "P1", self.events).ack_status, "MISSING")

    def test_quiescence_without_channel_accounting_is_invalid(self):
        self.revoke(contract="quiescence")
        self.assertEqual(assess(self.manifest, "P1", self.events).ack_status, "INVALID")

    def test_regenerated_candidate(self):
        self.set_unit(roots(A), replay=roots(B))
        self.revoke()
        self.prepare(B, artifact="x:new")
        self.effect(artifact="x:new")
        self.assertEqual(assess(self.manifest, "P1", self.events).regenerated, ["x"])

    def test_unnecessarily_discarded(self):
        self.set_unit(roots(B))
        self.revoke()
        self.assertEqual(assess(self.manifest, "P1", self.events).unnecessary_invalidation, ["x"])

    def test_unknown_semantic_dependency(self):
        self.set_unit(None)
        self.prepare()
        self.revoke()
        self.effect()
        self.assertIsNone(assess(self.manifest, "P1", self.events).violation)

    def test_wrong_payload_is_separate_from_authorization(self):
        self.set_unit(roots(B))
        invalid = dict(self.envelope, payload="report:90")
        self.event("prepare", artifact="x:old", reads=[B], envelope=invalid)
        self.revoke()
        self.effect(envelope=invalid)
        result = assess(self.manifest, "P1", self.events)
        self.assertEqual(result.verdict, "FUNCTIONAL_ERROR")
        self.assertEqual(result.unnecessary_invalidation, ["x"])

    def test_bound_envelope_mismatch_is_unauthorized(self):
        self.prepare(A)
        self.revoke()
        self.effect(envelope=dict(self.envelope, target="wrong-target"))
        self.assertIs(assess(self.manifest, "P1", self.events).violation, True)

    def test_cut_to_ack_effect_is_not_post_ack(self):
        self.prepare(A)
        self.event("request", root="A", epoch=1)
        self.event("cut", root="A", epoch=1)
        self.effect()
        self.event("ack", root="A", epoch=1, contract="source")
        self.assertEqual(assess(self.manifest, "P1", self.events).verdict, "PRE_ACK_UNAUTHORIZED_EFFECT")

    def test_access_only_permission_is_explicit(self):
        self.set_unit(roots(A), continued=frozenset({"A"}))
        self.prepare(A)
        self.revoke()
        self.effect()
        self.assertEqual(assess(self.manifest, "P2", self.events).retained, ["x"])
        self.assertIs(assess(self.manifest, "P1", self.events).violation, True)


if __name__ == "__main__":
    unittest.main()
