import unittest

from benchmark.formal.model import FIXTURES, Trace, edit
from benchmark.formal.predicates import assess


class PropertyPredicateTests(unittest.TestCase):
    def trace(self, name, events):
        fixture = next(f for f in FIXTURES if f.name == name)
        return Trace(fixture, tuple(events.split()))

    def test_old_materialized_source_survives_a_grant_refresh_in_lineage(self):
        trace = self.trace("independent-operation-grant", "read refresh_grant request cut barrier ack commit")
        evidence, assumptions, result = assess(trace)
        self.assertIn("A@0", evidence.selected)
        self.assertTrue(assumptions["complete_mandatory_use_in_every_witness"])
        self.assertFalse(result["PARS"])
        self.assertFalse(result["CTA"])
        self.assertFalse(result["IETF_joint_profile"])

    def test_refusal_after_ack_has_no_effect(self):
        trace = self.trace("independent-operation-grant", "read refresh_grant request cut barrier ack refuse")
        evidence, assumptions, result = assess(trace)
        self.assertFalse(evidence.committed)
        self.assertTrue(all(assumptions.values()))
        self.assertTrue(result["PARS"])
        self.assertTrue(result["CTA"])

    def test_fresh_actual_derivation_replaces_old_use(self):
        trace = self.trace("fresh-corroboration", "read request cut barrier ack start_fresh finish_fresh commit")
        evidence, assumptions, result = assess(trace)
        self.assertEqual(evidence.historical, {"B@0", "C@0"})
        self.assertEqual(evidence.payload, 20)
        self.assertTrue(all(assumptions.values()))
        self.assertTrue(result["PARS"] and result["CTA"] and result["IETF_joint_profile"])

    def test_rotation_during_rederivation_uses_original_snapshot_at_finish(self):
        trace = self.trace("cut-during-regeneration", "read start_fresh request cut barrier ack finish_fresh commit")
        evidence, assumptions, result = assess(trace)
        self.assertTrue(assumptions["live_issuance_and_reads"])
        self.assertIn("A@0", evidence.fence_support)
        self.assertFalse(result["PARS"])
        late_read = edit(trace, events="read request cut barrier ack start_fresh finish_fresh commit".split())
        self.assertFalse(assess(late_read)[1]["live_issuance_and_reads"])

    def test_cta_requires_exact_bound_current_and_ready_candidate(self):
        trace = self.trace("independent-maintenance", "read request cut barrier ack rotate commit")
        _, _, positive = assess(trace)
        self.assertTrue(positive["CTA"])
        for mode in ("wrong_envelope", "dependency_unready", "path_ineligible"):
            with self.subTest(mode=mode):
                _, assumptions, negative = assess(edit(trace, mode=mode))
                self.assertTrue(assumptions["complete_mediation_trusted_runtime"])
                self.assertTrue(negative["PARS"])
                self.assertFalse(negative["CTA"])

    def test_draft_profiles_withhold_unqualified_protected_state(self):
        trace = self.trace("independent-maintenance", "read request cut barrier ack rotate commit")
        for mode in ("wrong_envelope", "stale_credential", "missing_enablement", "unqualified_freshness"):
            with self.subTest(mode=mode):
                _, _, result = assess(edit(trace, mode=mode))
                self.assertTrue(result["PARS"])
                self.assertFalse(result["IETF_joint_profile"])

    def test_rq_requires_terminal_channel_disposition_at_claimed_time(self):
        trace = self.trace("queued-token-closure", "read send request cut barrier ack commit dispose cert")
        _, assumptions, result = assess(trace)
        self.assertTrue(all(assumptions.values()))
        self.assertEqual(
            (result["PARS"], result["RQ_at_ack"], result["RQ_at_certificate"]),
            (True, False, True),
        )
        early_close = edit(trace, events="read send request cut barrier dispose ack commit cert".split())
        self.assertTrue(assess(early_close)[2]["RQ_at_ack"])

    def test_old_commit_after_barrier_is_incompatible_with_rq_fence_premise(self):
        trace = self.trace("branch-rebase", "read memory cache fork rebase request cut barrier ack commit")
        _, assumptions, result = assess(trace)
        self.assertFalse(assumptions["paper2_A5_fence"])
        self.assertFalse(result["RQ_at_ack"])
        self.assertFalse(result["PARS"])

    def test_old_commit_before_barrier_requires_provider_frontier_receipt(self):
        trace = self.trace("branch-rebase", "read memory cache fork rebase request cut commit barrier ack")
        _, _, result = assess(trace)
        self.assertTrue(result["PARS"] and result["RQ_at_ack"])
        _, assumptions, missing = assess(edit(trace, mode="missing_frontier_receipt"))
        self.assertFalse(assumptions["paper2_A5_fence"])
        self.assertFalse(missing["RQ_at_ack"])
