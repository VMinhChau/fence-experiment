"""Checks for V2 carrier edges and the prompt-aware evaluation boundary."""

from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest

from benchmark.baselines import OriginalFence
from benchmark.model import Artifact, Envelope
from benchmark.policies import Policy
from experiments.semantic_revocation.protocol import PromptChannelFence
from experiments.semantic_revocation.workload import A, B


class ProtocolEdgesTest(unittest.TestCase):
    def artifact(self, name, parents=(), support=()):
        return Artifact(name, Envelope("publish", "config", name), "cache", "worker",
                        parents, frozenset(support))

    def test_historical_flat_support_blocks_stale_commit_but_loses_quarantine_edges(self):
        memo = self.artifact("memo", support=(A,))
        flattened = self.artifact("cache", support=(A,))
        related = self.artifact("cache", parents=("memo",), support=(A,))
        independent = self.artifact("regenerated", support=(B,))
        old = OriginalFence(Policy("P1"), (A, B))
        old.observe(memo)
        old.observe(flattened)
        new = PromptChannelFence(Policy("P1"), (A, B))
        new.observe_prompt(memo, (A,))
        new.observe_prompt(related, (A,))
        new.observe_prompt(independent, (B,))
        for gate, item in ((old, flattened), (new, related)):
            gate.cut("A", 1)
            self.assertFalse(gate.can_ack("A", 1))
            self.assertEqual(gate.frontiers["worker"].get("A"), 0)
            gate.install_barrier("A", 1)
            self.assertTrue(gate.can_ack("A", 1))
            self.assertIn("cache", gate.writers_fenced)
            gate.deliver(item)
            self.assertEqual(gate.frontiers["worker"].get("A"), 1)
            self.assertFalse(gate.decide(item, item.envelope).allowed)
        self.assertEqual(old.quarantine(memo), ["memo"])
        self.assertEqual(new.quarantine(memo), ["cache", "memo"])
        self.assertTrue(new.decide(independent, independent.envelope).allowed)


@unittest.skipUnless(find_spec("langgraph"), "optional LangGraph runtime unavailable")
class PromptLifecycleTest(unittest.TestCase):
    def test_semantic_v2_binds_actual_alias_and_recovery_channels(self):
        from experiments.semantic_revocation.__main__ import run_pilot
        from experiments.semantic_revocation.recorded import read_jsonl
        from experiments.semantic_revocation.workload import BY_CASE

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "v2"
            run_pilot(output, [BY_CASE[key] for key in ("C2", "C6", "C8")], "mock", 24, 120, arm="v2")
            manifest = json.loads((output / "manifest.json").read_text())
            self.assertEqual(manifest["arm_version"], PromptChannelFence.version)
            self.assertEqual(manifest["adapter_version"], PromptChannelFence.version)
            traces = {t["case"]: t["events"] for t in read_jsonl(output / "traces.jsonl") if t["world"] == "primary"}

            def binding(case, name):
                return next(e for e in traces[case] if e["event"] == "prompt_binding" and e["name"] == name)

            self.assertEqual(binding("C2", "original")["parents"], ["memory-note"])
            self.assertEqual(binding("C2", "original")["support"], [["A", 0]])
            self.assertEqual(binding("C6", "recovery")["parents"], [])
            self.assertEqual(binding("C6", "recovery")["support"], [["B", 0]])
            self.assertEqual(binding("C8", "original")["support"], [["A", 0]])

    def test_mixed_prompt_support_is_union_and_alias_edges_are_deduplicated(self):
        from io import StringIO

        from benchmark.live.provider import ModelJournal
        from experiments.semantic_revocation.runner import Run
        from experiments.semantic_revocation.workload import BY_CASE

        journal = ModelJournal("mock", limit=8, stream=StringIO())
        run = Run(BY_CASE["C2"], "primary", "P1", "v2", "lineage", journal, None)
        source_a, source_b = run.read("A"), run.read("B")
        _, actual = run.generate("memo", "memo", (source_a,))
        run.prepare("memo", (A,), (), actual, final=False)
        run.alias("cache", "memo")
        run.alias("branch", "cache")

        run.generate_candidate("mixed", ("cache", "branch", source_b), ())
        self.assertEqual(run.adapter.artifacts["mixed"].parents, ("memo",))
        self.assertEqual(run.adapter.derived["mixed"].support, {A, B})

        run.cut({})
        run.generate_candidate("filtered", ("branch", source_b), ())
        self.assertEqual(run.adapter.artifacts["filtered"].parents, ())
        self.assertEqual(run.adapter.derived["filtered"].support, {B})
        self.assertEqual(run.adapter.quarantine(run.adapter.artifacts["memo"]), ["memo", "mixed"])
        independent = run.adapter.artifacts["filtered"]
        self.assertTrue(run.adapter.decide(independent, independent.envelope).allowed)

    def test_bound_checkpoint_and_post_ack_filter(self):
        from experiments.semantic_revocation.__main__ import run_pilot
        from experiments.semantic_revocation.lifecycle import LIFECYCLE_CASES
        from experiments.semantic_revocation.oracle import validate_channels
        from experiments.semantic_revocation.recorded import read_jsonl

        case = LIFECYCLE_CASES[3]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "v2"
            run_pilot(output, [case], "mock", 24, 120, arm="v2", policy="P2", suite="lifecycle")
            trace = read_jsonl(output / "traces.jsonl")[0]
            requests = {r["request_id"]: r for r in read_jsonl(output / "model_requests.jsonl")}
            prepare, ack, effect = validate_channels(case, trace, requests)
            self.assertIsNotNone(ack)
            self.assertEqual(effect["name"], "original")
            self.assertEqual(prepare["original"]["support"], {A})
            binding = next(e for e in trace["events"] if e["event"] == "prompt_binding" and e["name"] == "original")
            self.assertEqual(binding["parents"], ["memory-note"])
            binding["parents"] = []
            with self.assertRaisesRegex(ValueError, "Runtime binding"):
                validate_channels(case, trace, requests)
            filtered = Path(directory) / "strict"
            run_pilot(filtered, [case], "mock", 24, 120, arm="v2", policy="P1", suite="lifecycle")
            trace = read_jsonl(filtered / "traces.jsonl")[0]
            self.assertTrue(any(e["event"] == "context_filter" for e in trace["events"]))
            self.assertEqual(read_jsonl(filtered / "oracle_results.jsonl")[0]["work"], "REGENERATED")

    def test_quiescence_requires_terminal_receipt_for_generated_queue(self):
        from experiments.semantic_revocation.__main__ import run_pilot
        from experiments.semantic_revocation.lifecycle import LIFECYCLE_CASES
        from experiments.semantic_revocation.recorded import read_jsonl

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "paper2"
            run_pilot(output, [LIFECYCLE_CASES[1]], "mock", 24, 120, arm="paper2", suite="lifecycle")
            events = read_jsonl(output / "traces.jsonl")[0]["events"]
            positions = {e["event"]: e["seq"] for e in events}
            self.assertLess(positions["ack_deferred"], positions["channel_receive"])
            self.assertLess(positions["channel_receive"], positions["ack"])
