import unittest

from resolve_ai.redaction import minimize_identifiers


class RedactionTests(unittest.TestCase):
    def test_common_identifiers_are_removed_before_model_input(self):
        text = "Email me at person@example.com or 415-555-1212; IMEI: 123456789012345."
        result = minimize_identifiers(text)
        self.assertNotIn("person@example.com", result)
        self.assertNotIn("415-555-1212", result)
        self.assertNotIn("123456789012345", result)
        self.assertEqual(result.count("[REDACTED]"), 3)


if __name__ == "__main__":
    unittest.main()
