"""Regression checks for the semantic comparison runner and its oracle."""

from importlib.util import find_spec
import tempfile
from pathlib import Path
import unittest


@unittest.skipUnless(find_spec("langgraph"), "optional LangGraph runtime unavailable")
class SemanticVariantsTest(unittest.TestCase):
    def run_arm(self, arm, case_ids, policy="P1"):
        from experiments.semantic_revocation.__main__ import run_pilot
        from experiments.semantic_revocation.metrics import summary
        from experiments.semantic_revocation.recorded import read_jsonl
        from experiments.semantic_revocation.workload import BY_CASE

        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / arm
            run_pilot(output, [BY_CASE[case] for case in case_ids], "mock", 192, 120, arm=arm, policy=policy)
            rows = {row["case"]: row for row in read_jsonl(output / "oracle_results.jsonl")}
            return rows, summary(output), read_jsonl(output / "traces.jsonl")

    def test_advisory_preserves_effects_and_records_overhead(self):
        cases = ("C3", "C4", "C6", "C9")
        v0, _, _ = self.run_arm("v0", cases)
        v1, metrics, _ = self.run_arm("v1", cases)
        for case in cases:
            for key in ("semantic_verdict", "work", "recorded_policy_violation", "candidates"):
                self.assertEqual(v0[case][key], v1[case][key])
            self.assertEqual(v0[case]["effect"]["payload"], v1[case]["effect"]["payload"])
        self.assertGreater(metrics["calls"]["primary_attribution"]["records"], 0)
        self.assertEqual(metrics["attribution_missing_source_flags"], 2)

    def test_v2_filters_retired_context_and_retains_independent_projection(self):
        rows, metrics, traces = self.run_arm("v2", ("C3", "C4", "C6", "C8"))
        self.assertEqual(rows["C3"]["work"], "RETAINED")
        self.assertIsNone(rows["C4"]["effect"])
        self.assertEqual(rows["C6"]["work"], "REGENERATED")
        self.assertEqual(rows["C6"]["candidates"]["recovery"]["possible"], [["B", 0]])
        self.assertIsNone(rows["C8"]["effect"])
        self.assertEqual(metrics["candidate_soundness"], {"SOUND_WITHIN_SCOPE": 5})
        self.assertTrue(all(event["channels"] == ["recovery-source-B"] for trace in traces
                            for event in trace["events"]
                            if event["event"] == "call_start" and event["name"] == "recovery"))

    def test_exact_rebind_separates_historical_and_current_witness(self):
        rows, metrics, _ = self.run_arm("paper2", ("C5",))
        self.assertEqual(rows["C5"]["work"], "REBOUND")
        self.assertEqual(rows["C5"]["historical_semantic_verdict"], "CONFIRMED_VIOLATION")
        self.assertEqual(metrics["recorded_support_pav"]["violations"], 1)
        self.assertEqual(metrics["observed_input_contract_pav"]["violations"], 0)
        self.assertEqual(metrics["semantic_pav"]["count"], 0)

    def test_reset_discards_old_future_and_p2_keeps_explicit_continuation(self):
        reset, _, reset_traces = self.run_arm("reset", ("C8",))
        self.assertIsNone(reset["C8"]["effect"])
        self.assertTrue(any(event["event"] == "reset_discarded_pending" for event in reset_traces[0]["events"]))
        p2, _, _ = self.run_arm("v2", ("C1",), "P2")
        self.assertEqual(p2["C1"]["work"], "RETAINED")
        self.assertFalse(p2["C1"]["recorded_policy_violation"])
