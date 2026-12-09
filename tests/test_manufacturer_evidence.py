import json
import unittest
from pathlib import Path

from resolve_ai.manufacturer_evidence import answer_from_manufacturer_programs


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "data/curated/manufacturer_programs_v3_20261111.json"


class ManufacturerEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = json.loads(INDEX.read_text(encoding="utf-8"))

    def test_pixel_7a_program_is_not_recall_or_device_eligibility(self):
        result = answer_from_manufacturer_programs(
            self.documents, "Pixel 7a swollen battery", model="Pixel 7a")
        self.assertEqual(result["status"], "MANUFACTURER_PROGRAM_CANDIDATES_REQUIRE_ELIGIBILITY_CHECK")
        self.assertTrue(result["citations"])
        self.assertTrue(all(c["source_type"] == "MANUFACTURER_SERVICE_PROGRAM"
                            and c["device_eligibility"] == "UNVERIFIED"
                            for c in result["citations"]))

    def test_exact_model_and_historical_gates(self):
        self.assertEqual(answer_from_manufacturer_programs(
            self.documents, "Pixel 4a battery", model="Pixel 4a 5G")["citations"], [])
        self.assertEqual(answer_from_manufacturer_programs(
            self.documents, "Pixel 7a battery swelling", model="Pixel 7a",
            cutoff="2025-05-01")["status"], "ABSTAIN_NO_HISTORICAL_PAGE_VERSION")


if __name__ == "__main__":
    unittest.main()
