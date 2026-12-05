"""Regression checks for the semantic comparison runner and its oracle."""

from importlib.util import find_spec
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch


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

    def test_mock_component_controls_keep_candidate_and_effect_evidence_distinct(self):
        from experiments.semantic_revocation.__main__ import run_pilot
        from experiments.semantic_revocation.protocol import ComponentProfile
        from experiments.semantic_revocation.recorded import read_jsonl
        from experiments.semantic_revocation.workload import BY_CASE

        cases = [BY_CASE[key] for key in ("C3", "C4", "C6", "C8")]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def run(name, **switches):
                batch = root / name
                run_pilot(batch, cases, "mock", 48, 120, arm="v2", components=ComponentProfile(**switches))
                return {row["case"]: row for row in read_jsonl(batch / "oracle_results.jsonl")}

            self.assertEqual(run("declared", prompt_support=False)["C3"]["work"], "REGENERATED")
            self.assertIsNone(run("no-original-filter", original_filter=False)["C4"]["effect"])
            both = run("no-support-or-filter", prompt_support=False, original_filter=False)
            self.assertEqual(both["C4"]["semantic_verdict"], "CONFIRMED_VIOLATION")
            self.assertIsNone(run("no-recovery-filter", recovery_filter=False)["C6"]["effect"])
            self.assertEqual(run("no-commit-check", commit_enforcement=False)["C8"]["semantic_verdict"],
                             "CONFIRMED_VIOLATION")
            with self.assertRaisesRegex(ValueError, "mock model"):
                run_pilot(root / "live", cases, "live", 48, 120, arm="v2", components=ComponentProfile())
            ComponentProfile(prompt_support=False).validate_for("v2", "live", BY_CASE["C3"])
            for switches in ({"original_filter": False}, {"recovery_filter": False}, {"commit_enforcement": False}):
                with self.subTest(switches=switches), self.assertRaisesRegex(ValueError, "mock model"):
                    run_pilot(root / "live", [BY_CASE["C3"]], "live", 48, 120, arm="v2",
                              components=ComponentProfile(**switches))
            recovery_ablation = ComponentProfile(recovery_filter=False)
            recovery_ablation.validate_for("v2", "replay", BY_CASE["C6"])
            recovery_ablation.validate_for("v2", "live", BY_CASE["C6"])
            original_ablation = ComponentProfile(original_filter=False)
            original_ablation.validate_for("v2", "replay", BY_CASE["C4"])
            original_ablation.validate_for("v2", "live", BY_CASE["C4"])
            for mode in ("live", "replay"):
                for switches in ({"original_filter": False, "recovery_filter": False},
                                 {"prompt_support": False}, {"commit_enforcement": False}):
                    with self.subTest(mode=mode, switches=switches), self.assertRaisesRegex(ValueError, "mock model"):
                        ComponentProfile(**switches).validate_for("v2", mode, BY_CASE["C6"])

    def test_context_study_drops_mixed_items_and_recovers_only_when_registered(self):
        from experiments.semantic_revocation.__main__ import run_pilot
        from experiments.semantic_revocation.context_study import CASES, ContextRun
        from experiments.semantic_revocation.recorded import read_jsonl

        cases = [case for case in CASES if case.id.startswith("mixed-only")]
        with tempfile.TemporaryDirectory() as directory:
            batch = Path(directory) / "context"
            run_pilot(batch, cases, "mock", 48, 120, arm="v2", run_type=ContextRun)
            rows = {row["case"]: row for row in read_jsonl(batch / "oracle_results.jsonl")}
            self.assertEqual(rows["mixed-only"]["work"], "REGENERATED")
            self.assertEqual(rows["mixed-only"]["candidates"]["recovery"]["possible"], [["B", 0]])
            self.assertIsNone(rows["mixed-only-no-recovery"]["effect"])
            for trace in read_jsonl(batch / "traces.jsonl"):
                original = next(event for event in trace["events"]
                                if event["event"] == "prompt_assembly" and event["name"] == "original")
                self.assertEqual((original["offered"], original["sent"]), (16, 0))

    def test_filtered_ifc_uses_serialized_labels_and_keeps_the_ifc_commit_gate(self):
        from experiments.semantic_revocation.__main__ import run_pilot
        from experiments.semantic_revocation.context_study import BY_ID, ContextRun
        from experiments.semantic_revocation.matched_context_study import FilteredIFCContextRun
        from experiments.semantic_revocation.recorded import read_jsonl

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, runner, expected in (("baseline", ContextRun, "REGENERATED"),
                                           ("filtered", FilteredIFCContextRun, "RETAINED")):
                batch = root / name
                run_pilot(batch, [BY_ID["items-128"]], "mock", 48, 120, arm="ifc", run_type=runner)
                oracle, = read_jsonl(batch / "oracle_results.jsonl")
                self.assertEqual(oracle["work"], expected)
            traces = read_jsonl(root / "filtered/traces.jsonl")
            for trace in traces:
                self.assertTrue(any(e["event"] == "decision" and e["name"] == "original"
                                    and e["reason"] == "current_flow_labels" for e in trace["events"]))
            self.assertEqual(oracle["candidates"]["original"]["support"], [["B", 0]])

    def test_context_live_profiles_use_groq_and_record_usage_and_setup_failures(self):
        from benchmark.live.provider import GROQ_MODEL, Groq
        from experiments.semantic_revocation.context_study import run_study
        from experiments.semantic_revocation.recorded import read_jsonl
        from experiments.semantic_revocation.workload import TASKS, mock_response

        def response(method, endpoint, payload=None):
            if (method, endpoint) == ("GET", "models"):
                return {"data": [{"id": GROQ_MODEL}]}
            self.assertEqual((method, endpoint, payload["max_completion_tokens"]), ("POST", "chat/completions", 512))
            messages = payload["messages"]
            kind = next(name for name, task in TASKS.items() if task == messages[-1]["content"])
            objects = dict(message["content"][len("Evidence "):].split("\n", 1) for message in messages[1:-1])
            content = mock_response(kind, tuple(objects), objects)
            return {"model": GROQ_MODEL, "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 3}}

        with tempfile.TemporaryDirectory() as directory, patch.dict("os.environ", {"GROQ_API_KEY": "fixture-key"}), \
                patch.object(Groq, "request", side_effect=response) as request, patch("benchmark.live.provider.sleep"):
            root = Path(directory)
            smoke = run_study(root / "smoke", 1, mode="live", profile="smoke")
            self.assertTrue(smoke["smoke_passed"])
            self.assertEqual((smoke["world_runs"], smoke["batch_results"][0]["real_model_calls"]), (2, 4))

            pilot = run_study(root / "pilot", 1, mode="live", profile="pilot")
            self.assertEqual((pilot["batches"], pilot["world_runs"], pilot["primary_pairs"]), (3, 18, 9))
            self.assertEqual(sum(batch["real_model_calls"] for batch in pilot["batch_results"]), 58)
            rows = read_jsonl(root / "pilot/primary_cases.jsonl")
            selected = next(row for row in rows if row["arm"] == "v2" and row["case"] == "items-128")
            self.assertEqual(selected["model_usage"]["input_tokens"], 48)
            self.assertEqual(selected["recovery_usage"]["logical_requests"], 0)
            manifest = json.loads((root / "pilot/1/P1/v2/manifest.json").read_text())
            self.assertEqual(manifest["model"]["provider"], "groq")

            request.side_effect = lambda method, endpoint, payload=None: (
                response(method, endpoint, payload) if method == "GET" else {})
            with self.assertRaisesRegex(ValueError, "Incomplete context batch"):
                run_study(root / "failed", 1, mode="live", profile="smoke")
            batch = root / "failed/1/P1/v2"
            self.assertEqual(len(read_jsonl(batch / "model_requests.jsonl")), 2)
            self.assertTrue(all(any(event["event"] == "context_setup_failed" for event in trace["events"])
                                for trace in read_jsonl(batch / "traces.jsonl")))
