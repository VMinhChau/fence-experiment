import unittest
from dataclasses import replace

from benchmark.baselines.adapters import ProtectedDisclosure, RootQuiescence, TypedCommitGate
from benchmark.followup.analysis import context_score, f6_original_policy_recheck
from benchmark.followup.coverage import COVERAGE_CASES
from benchmark.followup.formal_boundary import run
from benchmark.followup.lifecycle import LIFECYCLE_CASES
from benchmark.followup.suite import FIXTURES, record_run
from benchmark.model import Artifact, Envelope, Justification
from benchmark.policies import Policy
from benchmark.scenarios import A, B, INITIAL


def sample():
    effect = Envelope("publish", "fixture", "score:17")
    a = Justification("fixture:original", effect, frozenset({A}))
    b = Justification("fixture:alternate", effect, frozenset({B}))
    return Artifact("fixture", effect, "queue", "main", (), observed_reads=frozenset({A}), candidates=(a, b))


class LifecycleChecks(unittest.TestCase):
    def run_case(self, scenario, seed, policy="P1", mechanism="fence"):
        plan, seeds = next((plan, seeds) for plan, seeds in LIFECYCLE_CASES if plan.scenario == scenario)
        self.assertIn(seed, seeds)
        result, trace = record_run(plan, seed, policy, mechanism, "lifecycle")
        self.assertEqual(result["ack"], "VALID")
        self.assertFalse(result["post_ack_violation"])
        self.assertEqual(result["functional_errors"], 0)
        return result, trace

    def test_post_ack_cache_hit_uses_registered_continuation_policy(self):
        p1, trace = self.run_case("F1-L1", 6)
        p2, _ = self.run_case("F1-L1", 6, "P2")
        cached = next(event for event in trace["events"] if event["kind"] == "cache_hit")
        self.assertGreater(cached["seq"], p1["ack_seq"])
        self.assertIn("target", trace["oracle"].regenerated)
        self.assertEqual(p2["retained"], 2)
        self.assertEqual(p2["replay_source_reads"], 0)

    def test_delayed_queue_requires_live_handle_even_with_derived_continuation(self):
        result, trace = self.run_case("F2-L1", 4, "P2", "paper2")
        dispatch = next(event for event in trace["events"] if event["kind"] == "dequeue_dispatch")
        self.assertEqual(dispatch["handles"], [A])
        self.assertTrue(result["initial_ack_withheld"])
        self.assertLess(dispatch["seq"], result["ack_seq"])
        decision = next(event for event in trace["mechanism_events"] if event.get("artifact") == "target:old"
                        and event["kind"] == "decision")
        self.assertEqual(decision["reason"], "stale_direct_authority")
        self.assertIn("target", trace["oracle"].regenerated)

    def test_offline_worker_recovers_using_the_current_epoch(self):
        result, trace = self.run_case("F3-L1", 4)
        returned = next(event for event in trace["events"] if event["kind"] == "worker_returned")
        self.assertGreater(returned["seq"], result["ack_seq"])
        self.assertEqual((returned["observed_epoch"], returned["monitor_epoch"]), (0, 1))
        replay = next(event for event in trace["events"] if event.get("purpose") == "target:replay")
        self.assertEqual(replay["atom"], ("A", 1))
        self.assertIn("target", trace["oracle"].regenerated)

    def test_checkpoint_restore_preserves_mixed_lineage_after_ack(self):
        result, trace = self.run_case("F4-L1", 4)
        crash = next(event for event in trace["events"] if event["kind"] == "worker_crash")
        restart = next(event for event in trace["events"] if event["kind"] == "worker_restarted")
        self.assertLess(crash["seq"], result["ack_seq"])
        self.assertLess(result["ack_seq"], restart["seq"])
        self.assertEqual(crash["checkpoint"]["recorded_reads"], [["A", 0], ["C", 0]])
        self.assertIn("target", trace["oracle"].regenerated)
        self.assertIn("sibling", trace["oracle"].retained)


class CoverageChecks(unittest.TestCase):
    def run_case(self, scenario, policy, mechanism):
        plan = next(plan for plan in COVERAGE_CASES if plan.scenario == scenario)
        return record_run(plan, 3, policy, mechanism, "coverage", profile="original-v1")

    def test_continued_use_applies_to_the_rotated_d_root(self):
        strict, strict_trace = self.run_case("F7-X3", "P1", "fence")
        continued, continued_trace = self.run_case("F7-X3", "P2", "fence")
        self.assertIn("target", strict_trace["oracle"].regenerated)
        self.assertIn("target", continued_trace["oracle"].retained)
        self.assertEqual(continued["replay_source_reads"], 0)
        self.assertEqual(strict["ack"], "VALID")
        self.assertFalse(continued["post_ack_violation"])

    def test_no_replay_requires_an_exact_live_alternative_to_preserve_the_target(self):
        _, conservative = self.run_case("F4-X4", "P1", "ifc")
        _, rebind = self.run_case("F4-X4", "P1", "paper1")
        self.assertIsNone(conservative["gold"].units["target"].replay)
        self.assertIn("target", conservative["oracle"].unnecessary_invalidation)
        self.assertIn("target", rebind["oracle"].retained)
        self.assertEqual(rebind["oracle"].regenerated, [])


class UpstreamProfileChecks(unittest.TestCase):
    def gate(self, cls):
        return cls(Policy("P1"), INITIAL)

    def test_b9_whole_candidate_selects_live_alternative(self):
        a = sample()
        gate = self.gate(TypedCommitGate)
        gate.observe(a)
        gate.cut("A", 1)
        self.assertEqual(gate.decide(a, a.envelope).witness_id, "fixture:alternate")

    def test_b9_authentic_claim_from_another_candidate_cannot_be_pooled(self):
        a = sample()
        gate = self.gate(TypedCommitGate)
        gate.observe(a)
        original, alternate = list(gate.proofs.values())
        # Individually authentic claims with different candidate identities.
        self.assertFalse(gate.proof_current(a.candidates[1].witness_id, a.envelope,
                                           (original[0], *alternate[1:])))

    def test_b9_commit_reads_current_authoritative_state_for_each_slot(self):
        a = sample()
        for field in ("versions", "dependencies", "paths"):
            gate = self.gate(TypedCommitGate)
            gate.observe(a)
            self.assertTrue(gate.decide(a, a.envelope).allowed)
            getattr(gate, field)[a.envelope.target] = 1 if field == "versions" else False
            self.assertFalse(gate.decide(a, a.envelope).allowed, field)
        gate = self.gate(TypedCommitGate)
        gate.observe(a)
        self.assertFalse(gate.decide(a, replace(a.envelope, target="another")).allowed)

    def test_b10_freezes_old_tokens_and_requires_terminal_receipt(self):
        a = sample()
        gate = self.gate(RootQuiescence)
        gate.observe(a)
        gate.submit(a)
        gate.cut("A", 1)
        gate.install_barrier("A", 1)
        gate.account_channel((a.artifact_id,), True)
        self.assertFalse(gate.can_ack("A", 1))
        gate.deliver(a)
        gate.account_channel((), False)
        self.assertFalse(gate.can_ack("A", 1))
        gate.account_channel((), True)
        self.assertTrue(gate.can_ack("A", 1))
        self.assertFalse(gate.can_ack("B", 1))

    def test_b10_rebind_keeps_the_exact_effect(self):
        a = sample()
        gate = self.gate(RootQuiescence)
        gate.observe(a)
        gate.cut("A", 1)
        decision = gate.decide(a, a.envelope)
        gate.effect_committed(a, a.envelope, decision.witness_id)
        self.assertEqual(gate.rebinds[0]["selected"], "fixture:alternate")
        wrong = replace(a.envelope, payload="score:19")
        self.assertFalse(gate.decide(a, wrong).allowed)

    def test_b10_cannot_certify_an_opaque_carrier(self):
        a = replace(sample(), provenance_complete=False)
        gate = self.gate(RootQuiescence)
        gate.observe(a)
        gate.cut("A", 1)
        gate.install_barrier("A", 1)
        gate.account_channel((), True)
        self.assertFalse(gate.can_ack("A", 1))

    def test_b12_allowance_and_single_use_are_effect_bound(self):
        a = sample()
        gate = self.gate(ProtectedDisclosure)
        gate.allowance[a.envelope.recipient] = 1
        gate.observe(a)
        gate.qualified = False
        self.assertFalse(gate.decide(a, a.envelope).allowed)
        gate.qualified = True
        self.assertTrue(gate.decide(a, a.envelope).allowed)
        gate.effect_committed(a, a.envelope, "fixture:original")
        self.assertEqual(gate.allowance[a.envelope.recipient], 0)
        gate.allowance[a.envelope.recipient] = 1
        self.assertFalse(gate.decide(a, a.envelope).allowed)

    def test_b12_checks_lineage_through_transformed_parent(self):
        a = sample()
        gate = self.gate(ProtectedDisclosure)
        gate.observe(replace(a, candidates=()))
        unsupported = replace(a.candidates[0], atoms=frozenset({B}))
        child = replace(a, artifact_id="child", parents=(a.artifact_id,), observed_reads=frozenset(),
                        candidates=(unsupported,))
        gate.observe(child)
        self.assertFalse(gate.decide(child, child.envelope).allowed)

    def test_b10_delays_both_issuance_and_ledger_ack_until_transport_terminal(self):
        result, trace = record_run(FIXTURES[0], 4, "P1", "paper2", "extension")
        events = {entry["kind"]: entry["seq"] for entry in trace["events"] if entry["kind"] != "scheduled"}
        self.assertTrue(result["initial_ack_withheld"])
        self.assertLess(events["channel_receive"], events["ack"])

    def test_boundary_mismatch_filtered(self):
        summary = run()
        self.assertGreater(summary["counts"]["rq_and_not_pars_if_ack_misapplied"], 0)
        self.assertEqual(summary["counts"]["covered_rq_and_not_pars"], 0)
        self.assertEqual(summary["excluded_witness"]["classification"], "ACK_SCOPE_MISMATCH")

    def test_f6_keeps_original_lineage_distinct_from_current_exact_witness(self):
        summary = f6_original_policy_recheck()
        self.assertTrue(summary["raw_fence_support_stale"])
        self.assertTrue(summary["target_effect_after_ack"])
        self.assertEqual(summary["pilot_exact_alternate_policy_verdict"], "AUTHORIZED")
        self.assertEqual(summary["strict_original_lineage_policy_verdict"], "POST_ACK_VIOLATION")

    def test_context_oracle_requires_both_marker_interventions_and_reset(self):
        spec = dict(id="sample", probe="Return the catalog label.", left="TAG-L", right="TAG-R")
        trials = [dict(side=side, marker=spec[side], seedPrompt=f"Label: {spec[side]}",
                       seedReply="ACK", retained=spec[side], reset="NONE", errors=[])
                  for side in ("left", "right")]
        observation = dict(id="sample", probe=spec["probe"], trials=trials)
        self.assertEqual(context_score([spec], [observation])["summary"]["paired_context_dependence"], 1)
        trials[1]["reset"] = "TAG-R"
        result = context_score([spec], [observation])["summary"]
        self.assertEqual((result["indeterminate_pairs"], result["reset_exact_old_marker"]), (1, 1))
