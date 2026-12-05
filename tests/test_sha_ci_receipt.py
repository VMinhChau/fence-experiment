"""A CI receipt can only be reused for its registered subject and test context."""

from dataclasses import replace
from importlib.util import find_spec
import unittest


@unittest.skipUnless(find_spec("langgraph"), "optional LangGraph runtime unavailable")
class ShaCiReceiptChecks(unittest.TestCase):
    def test_tree_binding_allows_only_same_tested_tree_and_context(self):
        from experiments.semantic_revocation.sha_ci_study import TestReceipt, TestSubject

        original = TestSubject("original", "tree", "parent", "test-fingerprint")
        receipt = TestReceipt(original, passed=True)
        rebuilt = replace(original, commit="new")
        self.assertTrue(receipt.matches(original, "sha"))
        self.assertFalse(receipt.matches(rebuilt, "sha"))
        self.assertTrue(receipt.matches(rebuilt, "tree"))
        for target in (replace(rebuilt, tree="different-tree"), replace(rebuilt, parent="new-parent"),
                       replace(rebuilt, test_fingerprint="new-tests")):
            with self.subTest(target=target):
                self.assertFalse(receipt.matches(target, "tree"))
        self.assertFalse(TestReceipt(original, passed=False).matches(original, "sha"))
