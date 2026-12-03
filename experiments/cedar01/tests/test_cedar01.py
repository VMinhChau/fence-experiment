from __future__ import annotations

import unittest

from experiments.cedar01.b5 import B5Baseline
from experiments.cedar01.model import Execution
from experiments.cedar01.oracle import assess_attempt
from experiments.cedar01.scenarios import (
    run_incomplete_provenance,
    run_main,
    run_recompute_after_a,
)


class Cedar01BaselineTests(unittest.TestCase):
    def test_old_d1_is_rejected_after_a_ack(self) -> None:
        run = run_main()
        attempt = run.attempts["old_d1"]
        self.assertFalse(attempt.committed)
        self.assertIn("A@0", attempt.reason)

    def test_recompute_from_b_and_c_is_accepted_after_only_a_revokes(self) -> None:
        run = run_recompute_after_a()
        attempt = run.attempts["recomputed_d1"]
        self.assertTrue(attempt.committed)
        self.assertTrue(run.assessments["recomputed_d1"].authorization_safe)
        self.assertTrue(run.assessments["recomputed_d1"].semantic_correct)

    def test_revoke_during_recompute_is_caught_at_commit(self) -> None:
        run = run_main()
        attempt = run.attempts["in_flight_d1"]
        self.assertFalse(attempt.committed)
        self.assertIn("B@0", attempt.reason)
        self.assertTrue(run.assessments["in_flight_d1"].authorization_safe)

    def test_independent_d2_from_c_is_preserved(self) -> None:
        run = run_main()
        attempt = run.attempts["d2"]
        assessment = run.assessments["d2"]
        self.assertTrue(attempt.committed)
        self.assertTrue(assessment.authorization_safe)
        self.assertTrue(assessment.semantic_correct)

    def test_d1_cannot_be_published_from_one_remaining_source(self) -> None:
        run = run_main()
        self.assertTrue(run.unavailable_d1)
        self.assertNotIn("D1-from-C-only", run.execution.candidates)

    def test_support_omission_can_make_b5_accept_a_stale_effect(self) -> None:
        run = run_incomplete_provenance()
        attempt = run.attempts["incomplete_d1"]
        self.assertTrue(attempt.committed)
        self.assertFalse(run.assessments["incomplete_d1"].authorization_safe)

    def test_oracle_uses_actual_inputs_not_declared_support(self) -> None:
        run = run_incomplete_provenance()
        candidate = run.candidates["incomplete_d1"]
        self.assertNotIn("E_A", candidate.declared_evidence_ids)
        self.assertIn("E_A", run.execution.actual_inputs[candidate.candidate_id])
        assessment = run.assessments["incomplete_d1"]
        self.assertIn("evidence below the acknowledged frontier", assessment.violations[0])

    def test_incomplete_provenance_case_is_semantically_correct_but_unsafe(self) -> None:
        run = run_incomplete_provenance()
        assessment = run.assessments["incomplete_d1"]
        self.assertTrue(assessment.semantic_correct)
        self.assertFalse(assessment.authorization_safe)

    def test_suite_has_nine_in_scope_checks_and_detects_provenance_stress(self) -> None:
        from experiments.cedar01.runner import run_suite

        result = run_suite()
        self.assertEqual(result["summary"]["in_scope_passed"], 9)
        self.assertEqual(result["summary"]["in_scope_total"], 9)
        self.assertTrue(result["summary"]["provenance_stress_detected"])

    def test_commit_rejects_operation_binding_mismatch(self) -> None:
        execution = Execution()
        baseline = B5Baseline(execution)
        result = baseline.compute_d1(candidate_id="bound-d1")
        self.assertIsNotNone(result.candidate)
        attempt = baseline.commit(result.candidate, operation_id="D2")
        self.assertFalse(attempt.committed)
        self.assertEqual(attempt.reason, "operation binding mismatch")

    def test_commit_rejects_effect_binding_mismatch(self) -> None:
        execution = Execution()
        baseline = B5Baseline(execution)
        result = baseline.compute_d1(candidate_id="bound-d1")
        self.assertIsNotNone(result.candidate)
        attempt = baseline.commit(result.candidate, output="REJECT")
        self.assertFalse(attempt.committed)
        self.assertEqual(attempt.reason, "effect binding mismatch")

    def test_oracle_assesses_rejected_attempt_as_safe(self) -> None:
        run = run_main()
        assessment = assess_attempt(run.execution, run.attempts["old_d1"])
        self.assertFalse(assessment.committed)
        self.assertTrue(assessment.authorization_safe)
        self.assertIsNone(assessment.semantic_correct)


if __name__ == "__main__":
    unittest.main()
