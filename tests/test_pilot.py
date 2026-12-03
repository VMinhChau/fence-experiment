import unittest

from benchmark.oracle import assess
from benchmark.runner import run_one
from benchmark.scenarios import INITIAL, instances, manifest_for, PLANS


class PilotControls(unittest.TestCase):
    def compare(self, case, mechanism, policy="P1", seed=0, **options):
        plan = next(plan for plan in PLANS if plan.scenario == case)
        result, trace = run_one(plan, seed, mechanism, policy, **options)
        self.assertIsNone(result["error_message"])
        return result, trace

    def test_registered_inventory(self):
        rows = list(instances("pilot"))
        ids = {(plan.scenario, seed) for plan, seed in rows}
        self.assertEqual(len(ids), len(rows))
        self.assertEqual(
            [sum(case.startswith(family) for case, _ in ids) for family in ("F5", "F6", "F7", "CTX")],
            [12, 12, 12, 6],
        )

    def test_oracle_catches_opaque_context_and_hidden_deterministic_lineage(self):
        hidden, trace = self.compare("CTX-01", "fence", seed=3)
        self.assertEqual(hidden["failure_class"], "ASSUMPTION_VIOLATION")
        self.assertTrue(hidden["violation"])
        self.assertNotEqual(
            trace["ledger"][1]["original"], trace["ledger"][1]["perturbed"],
        )
        unknown, _ = self.compare("CTX-05", "fence", seed=3)
        self.assertIsNone(unknown["violation"])
        self.assertEqual(unknown["effect_count"], 0)
        self.assertEqual(unknown["oracle_verdict"], "INDETERMINATE")

    def test_service_ledger_grades_work_as_retained_or_recomputed(self):
        fence, _ = self.compare("F6-02", "fence")
        paper2, _ = self.compare("F6-02", "paper2")
        self.assertEqual((fence["retained_work"], fence["regenerated_work"]), (1, 1))
        self.assertEqual((paper2["retained_work"], paper2["regenerated_work"]), (2, 0))
        self.assertFalse(fence["violation"])
        self.assertFalse(paper2["violation"])

    def test_strict_and_access_contracts_change_a_real_effect(self):
        strict, _ = self.compare("F5-02", "fence")
        access, _ = self.compare("F5-02", "fence", "P2")
        self.assertEqual(strict["effect_count"], 1)
        self.assertEqual(access["effect_count"], 2)
        self.assertFalse(strict["violation"])
        self.assertFalse(access["violation"])

    def test_oracle_invalidates_a_wrong_channel_snapshot(self):
        result, trace = self.compare("F5-01", "paper2", seed=1, profile="v1")
        self.assertEqual(result["acknowledgment_status"], "VALID")
        snapshot = next(row for row in trace["ledger"] if row["kind"] == "channel_closed")
        self.assertEqual(snapshot["pending"], ("target:old",))
        snapshot["pending"] = ()
        verdict = assess(manifest_for("F5-01"), "P1", trace["ledger"])
        self.assertEqual(verdict.ack_status, "INVALID")
        self.assertIsNone(verdict.violation)

    def test_primary_runner_uses_current_profiles_and_waits_for_b10_receipt(self):
        for name, prefix in (("paper1", "B9-"), ("paper2", "B10-"), ("ietf", "B12-")):
            with self.subTest(name=name):
                row, _ = self.compare("F5-01", name, seed=1)
                self.assertTrue(row["mechanism_version"].startswith(prefix))
                self.assertTrue(row["mechanism_version"].endswith("-v3"))
        row, trace = self.compare("F5-01", "paper2", seed=1)
        ledger = trace["ledger"]
        self.assertEqual(row["acknowledgment_status"], "VALID")
        self.assertLess(next(r["seq"] for r in ledger if r["kind"] == "channel_receive"),
                        row["acknowledgment_time"])
        self.assertIn("target:old", trace["channel_evidence"]["terminal_receipts"])
        snapshot = next(r for r in reversed(ledger) if r["kind"] == "root_channel_snapshot")
        snapshot["enrolled"] = []
        verdict = assess(manifest_for("F5-01"), "P1", ledger, require_terminal_channel=True)
        self.assertEqual(verdict.ack_status, "INVALID")

    def test_batch_fixture_read_and_rollover_authorization_independent(self):
        original, old_trace = self.compare("F7-03", "fence", seed=3)
        self.assertFalse(original["violation"])
        reads = [row for row in old_trace["ledger"] if row["kind"] == "read"]
        self.assertEqual({tuple(row["atom"]) for row in reads if row["purpose"] == "target:replay"},
                         {("A", 1), ("C", 0)})
        self.assertNotIn(("A", 1), INITIAL)


if __name__ == "__main__":
    unittest.main()
