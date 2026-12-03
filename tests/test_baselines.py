import unittest
from dataclasses import replace

from authority.fence import Artifact as SupportedArtifact
from authority.fence import Fence
from benchmark.baselines import V1_ADAPTERS
from benchmark.model import Artifact, Envelope, Justification
from benchmark.policies import Policy

A, B, C = ("A", 0), ("B", 0), ("C", 0)
EXACT = Envelope("publish", "release", "build:17")


class BaselineConformance(unittest.TestCase):
    def adapter(self, name, policy="P1", continued=()):
        return V1_ADAPTERS[name](Policy(policy, frozenset(continued)), (A, B, C))

    def candidate(self, adapter, reads=(A,), handles=(), alternates=(), known=True):
        adapter.observe(Artifact("source", EXACT, "tool", "worker", (), frozenset(reads)))
        patch = Artifact(
            "patch", EXACT, "rebase", "worker", ("source",),
            handles=frozenset(handles), provenance_complete=known,
            candidates=(Justification("patch:original", EXACT, frozenset(reads)), *alternates),
        )
        adapter.observe(patch)
        return patch

    def cut(self, adapter):
        adapter.cut("A", 1)
        adapter.install_barrier("A", 1)

    def test_epoch_checks_a_stamp_and_admits_unstamped_material(self):
        naive = self.adapter("naive")
        epoch = self.adapter("epoch")
        for adapter in (naive, epoch):
            patch = self.candidate(adapter, handles=(A,))
            self.cut(adapter)
            self.assertEqual(adapter.decide(patch, EXACT).allowed, adapter is naive)
            self.assertTrue(adapter.decide(replace(patch, handles=frozenset()), EXACT).allowed)

    def test_unchanged_fence_core(self):
        fence = Fence()
        patch = fence.derive("patch", "data", SupportedArtifact("source", "", {A}))
        self.assertTrue(fence.validate_commit(patch))
        fence.revoke("A", 1)
        self.assertFalse(fence.validate_commit(patch))

    def test_fence_joins_frontier_before_commit_and_quarantines_descendants(self):
        adapter = self.adapter("fence")
        patch = self.candidate(adapter)
        adapter.observe(replace(patch, artifact_id="queued", parents=("patch",)))
        adapter.cut("A", 1)
        self.assertFalse(adapter.can_ack("A", 1))
        self.assertEqual(adapter.frontiers["worker"].get("A"), 0)
        adapter.install_barrier("A", 1)
        self.assertTrue(adapter.can_ack("A", 1))
        self.assertIn("patch", adapter.writers_fenced)
        self.assertFalse(adapter.decide(patch, EXACT).allowed)
        self.assertEqual(adapter.frontiers["worker"].get("A"), 1)
        self.assertEqual(adapter.quarantine(patch), ["patch", "queued"])

    def test_reset_discards_independent_old_work_and_allows_fresh_replay(self):
        adapter = self.adapter("reset")
        patch = self.candidate(adapter, reads=(B,))
        self.cut(adapter)
        self.assertFalse(adapter.decide(patch, EXACT).allowed)
        fresh = replace(patch, artifact_id="fresh", parents=(), observed_reads=frozenset({B}))
        adapter.observe(fresh)
        self.assertTrue(adapter.decide(fresh, EXACT).allowed)

    def test_cta_requires_one_complete_justification(self):
        adapter = self.adapter("paper1")
        patch = self.candidate(adapter)
        self.cut(adapter)
        enough = Justification("current", EXACT, frozenset({B, C}))
        incomplete = tuple(
            replace(enough, witness_id=slot, **{slot: False})
            for slot in ("grant", "premises", "dependencies", "path")
        )
        self.assertFalse(adapter.decide(replace(patch, candidates=incomplete), EXACT).allowed)
        self.assertTrue(adapter.decide(replace(patch, candidates=(*incomplete, enough)), EXACT).allowed)
        self.assertFalse(adapter.decide(patch, EXACT).allowed)

    def test_cta_rejects_proof_bound_to_another_effect(self):
        adapter = self.adapter("paper1")
        wrong = Justification("patch:alternate", replace(EXACT, target="wrong"), frozenset({B}))
        patch = self.candidate(adapter, alternates=(wrong,))
        self.cut(adapter)
        self.assertFalse(adapter.decide(patch, EXACT).allowed)

    def test_quiescence_needs_sink_barrier_and_exact_channel_inventory(self):
        adapter = self.adapter("paper2")
        patch = self.candidate(adapter)
        adapter.submit(patch)
        adapter.cut("A", 1)
        self.assertFalse(adapter.account_channel({"patch"}, True))
        adapter.install_barrier("A", 1)
        self.assertFalse(adapter.can_ack("A", 1))
        self.assertFalse(adapter.account_channel(set(), True))
        self.assertFalse(adapter.account_channel({"patch"}, False))
        self.assertTrue(adapter.account_channel({"patch"}, True))
        self.assertTrue(adapter.can_ack("A", 1))
        adapter.deliver(patch)
        self.assertFalse(adapter.decide(patch, EXACT).allowed)

    def test_quiescence_preserves_exact_independent_conjunction(self):
        adapter = self.adapter("paper2")
        alt = Justification("patch:alternate", EXACT, frozenset({B, C}))
        patch = self.candidate(adapter, reads=(A, C), alternates=(alt,))
        self.cut(adapter)
        self.assertEqual(adapter.decide(patch, EXACT).reason, "exact_independent_rebind")
        self.assertFalse(adapter.decide(patch, replace(EXACT, payload="changed")).allowed)
        adapter.cut("C", 1)
        self.assertFalse(adapter.decide(patch, EXACT).allowed)

    def test_ifc_carries_input_labels_and_accepts_recomputation(self):
        adapter = self.adapter("ifc")
        patch = self.candidate(adapter, reads=(A, B))
        self.cut(adapter)
        self.assertFalse(adapter.decide(patch, EXACT).allowed)
        fresh = replace(patch, artifact_id="fresh", parents=(), observed_reads=frozenset({B}))
        adapter.observe(fresh)
        self.assertTrue(adapter.decide(fresh, EXACT).allowed)

    def test_draft_requires_current_fence_and_authorized_actual_release(self):
        adapter = self.adapter("ietf")
        patch = self.candidate(adapter, reads=(B,))
        adapter.cut("A", 1)
        self.assertFalse(adapter.decide(patch, EXACT).allowed)
        adapter.install_barrier("A", 1)
        self.assertTrue(adapter.decide(patch, EXACT).allowed)
        for field in ("recipient", "purpose", "generation"):
            with self.subTest(field=field):
                wrong = replace(EXACT, **{field: 1 if field == "generation" else "other"})
                proof = Justification("properly_bound", wrong, frozenset({B}))
                self.assertFalse(adapter.decide(replace(patch, envelope=wrong, candidates=(proof,)), wrong).allowed)

    def test_explicit_retention_never_authorizes_stale_direct_access(self):
        for name in ("fence", "ifc", "paper1", "paper2", "ietf"):
            with self.subTest(name=name):
                adapter = self.adapter(name, "P2", ("A",))
                patch = self.candidate(adapter)
                self.cut(adapter)
                self.assertTrue(adapter.decide(patch, EXACT).allowed)
                self.assertFalse(adapter.decide(replace(patch, handles=frozenset({A})), EXACT).allowed)

    def test_all_mechanisms_withhold_when_provenance_is_known_incomplete(self):
        for name in V1_ADAPTERS:
            with self.subTest(name=name):
                adapter = self.adapter(name)
                patch = self.candidate(adapter, known=False)
                self.cut(adapter)
                self.assertFalse(adapter.decide(patch, EXACT).allowed)


if __name__ == "__main__":
    unittest.main()
