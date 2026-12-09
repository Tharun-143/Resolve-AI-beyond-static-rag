import unittest

from resolve_ai.grounding import evidence_brief


class GroundingTests(unittest.TestCase):
    def test_brief_uses_exact_fields_and_requires_record_identity(self):
        record = {"RecallNumber": "123", "Title": "Example Phone Batteries Recalled Due to Fire Hazard",
                  "URL": "https://www.cpsc.gov/Recalls/2026/example-phone-batteries-recalled-due-to-fire-hazard",
                  "Hazards": [{"Name": "The battery can overheat."}]}
        hit = {"recall_number": "123", "title": record["Title"], "official_url": record["URL"]}
        result = evidence_brief([record], {"evidence": [hit]})
        self.assertEqual(result["citations"][0]["hazard_excerpts"], ["The battery can overheat."])
        self.assertEqual(result["citations"][0]["product_applicability"], "UNVERIFIED")
        hit["official_url"] = "https://www.cpsc.gov/Recalls/2026/unrelated-product"
        self.assertEqual(evidence_brief([record], {"evidence": [hit]})["status"], "ABSTAIN_SOURCE_MISMATCH")

    def test_empty_retrieval_abstains_without_absence_claim(self):
        result = evidence_brief([], {"evidence": []})
        self.assertEqual(result["status"], "ABSTAIN_NO_CITED_EVIDENCE")
        self.assertIsNone(result["summary"])


if __name__ == "__main__":
    unittest.main()
