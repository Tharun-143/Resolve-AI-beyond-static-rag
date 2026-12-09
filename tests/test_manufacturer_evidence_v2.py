import json
import unittest
from pathlib import Path

from resolve_ai.manufacturer_evidence_v2 import answer_from_manufacturer_programs_v2


ROOT = Path(__file__).resolve().parents[1]


class ManufacturerIssueGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = json.loads((ROOT / "data/curated/manufacturer_programs_v3_20261111.json")
                                   .read_text(encoding="utf-8"))

    def test_reviewed_unsupported_issues_abstain(self):
        for query, model in (
            ("Is a cracked Pixel 4a screen covered by the battery program?", "Pixel 4a"),
            ("Does iPhone 14 Plus have a swollen battery program?", "iPhone 14 Plus"),
            ("Does the Pixel 7a program repair the rear camera?", "Pixel 7a"),
        ):
            with self.subTest(query=query):
                result = answer_from_manufacturer_programs_v2(self.documents, query, model=model)
                self.assertEqual(result["status"], "ABSTAIN_UNSUPPORTED_PROGRAM_ISSUE")
                self.assertEqual(result["citations"], [])

    def test_reviewed_program_issues_keep_official_citations(self):
        for query, model in (
            ("Pixel 7a battery swelling", "Pixel 7a"),
            ("Pixel 6a battery performance program", "Pixel 6a"),
            ("Pixel 4a battery performance update", "Pixel 4a"),
            ("iPhone 14 Plus rear camera no preview", "iPhone 14 Plus"),
        ):
            with self.subTest(query=query):
                result = answer_from_manufacturer_programs_v2(self.documents, query, model=model)
                self.assertTrue(result["citations"])
                self.assertTrue(all(hit["device_eligibility"] == "UNVERIFIED"
                                    for hit in result["citations"]))


if __name__ == "__main__":
    unittest.main()
