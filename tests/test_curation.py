import unittest

from resolve_ai.curation import Groups, candidate_stratum, iso_date


class CurationTests(unittest.TestCase):
    def test_candidate_strata_keep_incidental_mentions_separate(self):
        self.assertEqual(candidate_stratum({
            "Product Description": "Pixel phone handset", "Product Type": "Telephones or Telephone Accessories (550)",
            "Incident Description": "overheated"}), "product_keyword_telephone_type")
        self.assertEqual(candidate_stratum({
            "Product Description": "chair", "Product Type": "Furniture", "Incident Description": "I reached for my cell phone"}),
            "incident_only_keyword")

    def test_grouping_removes_raw_text_and_keeps_different_models_separate(self):
        text = " ".join(["phone battery became hot during charging"] * 8)
        rows = [
            {"source_record_id": "A", "product_type": "Telephone", "model_key": "model-a", "_raw_text": text},
            {"source_record_id": "B", "product_type": "Telephone", "model_key": "model-a", "_raw_text": text},
            {"source_record_id": "C", "product_type": "Telephone", "model_key": "model-b", "_raw_text": text},
        ]
        result = Groups(rows).assign()
        self.assertEqual(result["independent_groups"], 2)
        self.assertEqual(rows[0]["group_id"], rows[1]["group_id"])
        self.assertNotEqual(rows[0]["group_id"], rows[2]["group_id"])
        self.assertTrue(all("_raw_text" not in row and "model_key" not in row for row in rows))

    def test_dates_are_explicitly_parsed(self):
        self.assertEqual(iso_date("5/8/2026"), "2026-05-08")
        self.assertIsNone(iso_date("bad"))


if __name__ == "__main__":
    unittest.main()
