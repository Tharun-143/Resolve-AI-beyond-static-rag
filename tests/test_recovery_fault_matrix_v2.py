import hashlib
import json
import unittest

from resolve_ai.recovery_fault_matrix_v2 import run_fault_matrix


class RecoveryFaultMatrixV2Tests(unittest.TestCase):
    def test_invalid_fallbacks_rejected_by_gate(self):
        source = [{"RecallNumber": "17011", "Description": "Galaxy Note7 replacement phones",
                   "Title": "Galaxy Note7 replacement recall", "URL": "https://www.cpsc.gov/Recalls/2017/test",
                   "Hazards": []}]
        raw = json.dumps(source).encode("utf-8")
        cases = [{"id": "A", "query": "Galaxy Note7 replacement phones", "model": "Galaxy Note7"}]
        report = run_fault_matrix(raw, hashlib.sha256(raw).hexdigest(), cases, {"A": "17011"})
        self.assertEqual(len(report["runs"]), 12)
        by_key = {(row["fault"], row["policy"]): row for row in report["runs"]}
        self.assertFalse(by_key["fallback_malformed_json", "hash_gated_fallback"]["fallback_used"])
        self.assertFalse(by_key["fallback_hash_mismatch", "hash_gated_fallback"]["fallback_used"])
        self.assertEqual(by_key["fallback_malformed_json", "fixed_fallback"]["error"],
                         "FALLBACK_PARSE_FAILED")
        self.assertTrue(by_key["fallback_hash_mismatch", "fixed_fallback"]["fallback_used"])


if __name__ == "__main__":
    unittest.main()
