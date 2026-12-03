from dataclasses import replace
import unittest

from benchmark.baselines import ADAPTER_PROFILES, DEFAULT_PROFILE, ORIGINAL_PROFILE
from benchmark.baselines.original import ordered_source_support
from benchmark.model import Artifact, Envelope
from benchmark.policies import Policy
from benchmark.runner import run_one
from benchmark.scenarios import A, B, C, INITIAL, PLANS


class OriginalBaselineConformance(unittest.TestCase):
    def adapter(self, name):
        return ADAPTER_PROFILES[ORIGINAL_PROFILE][name](Policy("P1"), INITIAL)

    def observe(self, adapter, name, carrier, *, source=None, parents=(), agent="worker", target=None):
        reads = frozenset({source}) if source else frozenset()
        artifact = Artifact(name, Envelope("publish", target or name, "value:17"), carrier, agent,
                            tuple(parent.artifact_id for parent in parents), reads)
        adapter.observe(artifact)
        return artifact

    def test_new_profile_does_not_change_default_adapter_classes(self):
        current = ADAPTER_PROFILES[DEFAULT_PROFILE]
        profile = ADAPTER_PROFILES[ORIGINAL_PROFILE]
        self.assertEqual(len(current), 8)
        self.assertEqual(len(profile), 13)
        self.assertEqual(current, {name: profile[name] for name in current})

    def test_b3_discards_state_of_agent_that_touched_source_and_leaves_escaped_copy(self):
        adapter = self.adapter("restart")
        adapter.observe_read(A, 17, "worker")
        local = self.observe(adapter, "local", "patch", source=B)
        escaped = self.observe(adapter, "escaped", "queue", source=A)
        clean = self.observe(adapter, "clean", "patch", source=C, agent="main")
        adapter.submit(escaped)
        adapter.cut("A", 1)
        stale_child = self.observe(adapter, "late", "patch", parents=(local,))
        fresh = self.observe(adapter, "fresh", "patch", source=B)
        self.assertFalse(adapter.context_available("worker"))
        self.assertTrue(adapter.context_available("main"))
        for artifact, expected in ((local, False), (escaped, True), (clean, True),
                                   (stale_child, False), (fresh, True)):
            self.assertEqual(adapter.decide(artifact, artifact.envelope).allowed, expected)

    def test_b4_undo_restores_full_memory_state_even_if_suffix_was_independent(self):
        adapter = self.adapter("chronomem")
        older = self.observe(adapter, "earlier-version", "memory", source=B, target="same-key")
        faulty = self.observe(adapter, "later-version", "memory", source=A, target="same-key")
        unrelated = self.observe(adapter, "unrelated", "memory", source=C, target="other-key")
        exported = self.observe(adapter, "exported", "patch", parents=(faulty,))
        adapter.cut("A", 1)
        late = self.observe(adapter, "late", "patch", parents=(faulty,))
        self.assertEqual(adapter.active, {"same-key": older.artifact_id})
        for artifact, expected in ((faulty, False), (unrelated, False), (exported, True), (late, False)):
            self.assertEqual(adapter.decide(artifact, artifact.envelope).allowed, expected)

    def test_b5_uses_declared_edges_and_does_not_recursively_reuse_affected_support(self):
        adapter = self.adapter("dependency-rollback")
        diagnosed = self.observe(adapter, "diagnosed", "memory", source=A)
        unrelated = self.observe(adapter, "unrelated", "read", source=B)
        supported = self.observe(adapter, "supported", "patch", parents=(diagnosed, unrelated))
        transitive = self.observe(adapter, "transitive", "queue", parents=(supported,))
        adapter.cut("A", 1)
        self.assertEqual(adapter.affected, {"diagnosed", "supported", "transitive"})
        self.assertTrue(adapter.decide(unrelated, unrelated.envelope).allowed)
        self.assertEqual(adapter.decide(supported, supported.envelope).reason, "unaffected_predecessor")
        self.assertFalse(adapter.decide(transitive, transitive.envelope).allowed)

    def test_b5_accepts_exact_sealed_alternative_and_oracle_checks_the_effect(self):
        plan = next(plan for plan in PLANS if plan.scenario == "F6-02")
        row, trace = run_one(plan, 0, "dependency-rollback", "P1", profile=ORIGINAL_PROFILE)
        self.assertIsNone(row["error_message"])
        self.assertFalse(row["violation"])
        self.assertEqual((row["retained_work"], row["regenerated_work"]), (2, 0))
        effect = next(event for event in trace["ledger"] if event["kind"] == "effect")
        self.assertEqual(effect["witness"], "target:alternate")

    def test_b6_ordered_patchtest_rejects_negation_reordering_and_invalid_quote(self):
        source = "User prefers cold green tea today"
        evidence = "prefers cold green tea"
        self.assertTrue(ordered_source_support("green tea", evidence, source))
        self.assertFalse(ordered_source_support("not green tea", evidence, source))
        self.assertFalse(ordered_source_support("tea green", evidence, source))
        self.assertFalse(ordered_source_support("tea", "prefers green tea", source))
        self.assertFalse(ordered_source_support("7", "7", "17"))

    def test_b6_restores_the_application_map_and_does_not_admit_unsupported_writes(self):
        adapter = self.adapter("memtxn")
        for source in (A, B, C):
            adapter.observe_read(source, 17, "worker")
        stable = self.observe(adapter, "stable", "memory", source=B, target="one")
        self.observe(adapter, "faulty", "memory", source=A, target="one")
        self.observe(adapter, "other-key", "memory", source=C, target="two")
        unsupported = Artifact("unsupported", Envelope("publish", "three", "value:100"), "memory",
                               "worker", (), frozenset({B}))
        adapter.observe(unsupported)
        self.assertEqual(adapter.active, {"one": "faulty", "two": "other-key"})
        self.assertFalse(adapter.decide(unsupported, unsupported.envelope).allowed)
        adapter.cut("A", 1)
        self.assertEqual(adapter.active, {"one": stable.artifact_id})
        self.assertEqual(adapter.journal[-1]["removed"], ["faulty", "other-key"])

    def test_b7_requires_current_direct_privilege_and_preapproved_effect_scope(self):
        adapter = self.adapter("authority-enforcement")
        adapter.configure_release(frozenset({"release"}))
        copied = self.observe(adapter, "copy", "patch", source=A, target="release")
        stamped = replace(copied, handles=frozenset({A}))
        outside = replace(copied, envelope=replace(copied.envelope, recipient="outside"))
        new_target = replace(copied, envelope=replace(copied.envelope, target="unapproved"))
        self.assertTrue(adapter.decide(stamped, stamped.envelope).allowed)
        self.assertFalse(adapter.decide(outside, outside.envelope).allowed)
        self.assertFalse(adapter.decide(new_target, new_target.envelope).allowed)
        adapter.cut("A", 1)
        self.assertTrue(adapter.can_ack("A", 1))
        self.assertFalse(adapter.decide(stamped, stamped.envelope).allowed)
        self.assertTrue(adapter.decide(copied, copied.envelope).allowed)
