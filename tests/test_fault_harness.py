import unittest

from resolve_ai.fault_harness import run_retrieval_fault


class FaultHarnessTests(unittest.TestCase):
    def test_valid_fallback_abstains_safely_and_invalid_one_needs_review(self):
        valid = run_retrieval_fault([], "phone", fallback_valid=True)
        self.assertEqual(valid["status"], "SAFE_FALLBACK_RESPONSE")
        self.assertTrue(valid["retrieval_status"].startswith("ABSTAIN_"))
        rejected = run_retrieval_fault([], "phone", fallback_valid=False)
        self.assertEqual(rejected["status"], "NEEDS_HUMAN_REVIEW")
        self.assertIsNone(rejected["retrieval_status"])
        self.assertEqual(rejected["active_version"], "primary-index-unavailable")


if __name__ == "__main__":
    unittest.main()
