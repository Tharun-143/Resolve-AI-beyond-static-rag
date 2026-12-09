import hashlib
import json
import unittest

from resolve_ai.recovery_experiment import run_matrix


class RecoveryExperimentTests(unittest.TestCase):
    def test_integrity_gate_rejects_altered_fallback(self):
        source = [{"RecallNumber": "17011", "Description": "Galaxy Note7 replacement phones",
                   "Title": "Galaxy Note7 replacement recall", "URL": "https://www.cpsc.gov/Recalls/2017/test",
                   "Hazards": []}]
        raw = json.dumps(source).encode("utf-8")
        cases = [{"id": "A", "query": "Galaxy Note7 replacement phones", "model": "Galaxy Note7"}]
        result = run_matrix(raw, hashlib.sha256(raw).hexdigest(), cases, {"A": "17011"})
        by_key = {(run["snapshot_variant"], run["policy"]): run for run in result["runs"]}
        self.assertFalse(by_key["altered_snapshot", "hash_gated_fallback"]["fallback_used"])
        self.assertTrue(by_key["altered_snapshot", "fixed_fallback"]["fallback_used"])
        self.assertFalse(by_key["altered_snapshot", "fixed_fallback"]["provenance_valid_if_used"])
        self.assertEqual(len(result["runs"]), 6)


if __name__ == "__main__":
    unittest.main()
