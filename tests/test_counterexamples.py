import unittest

from benchmark.formal.model import FIXTURES, Trace, edit
from benchmark.formal.search import reverse_after_ack, run


class CounterexampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary, records = run()
        cls.records = {record["id"]: record for record in records}

    def test_bounded_search_checks_both_directions(self):
        self.assertEqual(self.summary["traces"], 1440)
        self.assertEqual(self.summary["prefix_states"], 2657)
        for name, direction in self.summary["directions"].items():
            with self.subTest(name=name):
                self.assertGreater(direction["applicable"], 0)
                self.assertEqual(direction["peer_not_imply_pars"], 0)

    def test_nondegenerate_reverse_witnesses_follow_a_genuine_ack(self):
        for prop in ("CTA", "RQ_at_ack", "IETF9_profile", "IETF10_profile", "IETF_joint_profile"):
            with self.subTest(prop=prop):
                record = self.records["reverse-" + prop]
                self.assertFalse(record["failed_gates"])
                self.assertTrue(record["verdicts"]["PARS"])
                self.assertIs(record["verdicts"][prop], False)
                self.assertTrue(record["original_fence_replay"]["kernel_live_check"])
                positions = {event["event"]: event["seq"] for event in record["ledger"]}
                self.assertLess(positions["ack"], positions["commit"])

    def test_each_reported_witness_is_deletion_minimal(self):
        sources = {fixture.name: fixture for fixture in FIXTURES}
        for record in self.records.values():
            if record["classification"] != "VALID_FORMAL_COUNTEREXAMPLE":
                continue
            prop = record["compared_property"]
            trace = Trace(sources[record["fixture"]["name"]], tuple(e["event"] for e in record["ledger"]))
            self.assertTrue(reverse_after_ack(trace, prop))
            for i, event in enumerate(trace.events):
                if event in ("read", "commit"):
                    continue
                shortened = edit(trace, events=trace.events[:i] + trace.events[i + 1:])
                self.assertFalse(reverse_after_ack(shortened, prop))

    def test_invalid_cases_exercise_distinct_independent_gates(self):
        expected = {
            "operation-grant-only": "complete_mandatory_use_in_every_witness",
            "old-authority-reservation": "same_policy",
            "same-bytes-old-rebind": "complete_mandatory_use_in_every_witness",
            "sound-conservative-overtag": "support_alignment",
            "omitted-source-tag": "fence_A5_sound_support",
            "omitted-queue-manifest": "paper2_A6_manifest",
            "premature-local-ack": "boundary_and_event_order",
            "non-atomic-effect-attribution": "boundary_and_event_order",
        }
        for label, gate in expected.items():
            with self.subTest(label=label):
                self.assertIn(gate, self.records[label]["failed_gates"])

    def test_conservative_label_mismatch_is_visible_without_missing_true_provenance(self):
        record = self.records["sound-conservative-overtag"]
        self.assertEqual(record["failed_gates"], ["support_alignment"])
        self.assertTrue(record["assumptions"]["same_policy"])
        self.assertTrue(record["assumptions"]["fence_A5_sound_support"])
        self.assertFalse(record["verdicts"]["PARS"])
        self.assertTrue(record["verdicts"]["IETF_joint_profile"])
