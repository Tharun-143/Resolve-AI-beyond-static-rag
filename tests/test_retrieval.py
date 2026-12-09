import unittest

from resolve_ai.retrieval import search_recalls, handset_notice_candidate


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.records = [
            {"RecallNumber": "A1", "Title": "Phone battery recall", "Description": "Battery overheating", "URL": "https://www.cpsc.gov/Recalls/phone-battery-a", "LastPublishDate": "2024-01-01T00:00:00", "RecallDate": "2023-12-20", "Products": [{"Name": "Phone", "Model": "AB12"}]},
            {"RecallNumber": "A2", "Title": "Phone battery recall", "Description": "Later notice", "URL": "https://www.cpsc.gov/Recalls/phone-battery-b", "LastPublishDate": "2025-01-01T00:00:00", "RecallDate": "2024-12-20"},
            {"RecallNumber": "X", "Title": "Phone battery recall", "Description": "Injected URL", "URL": "https://evil.example/Recalls/test", "LastPublishDate": "2024-01-01T00:00:00"},
        ]

    def test_cutoff_and_url_gate(self):
        result = search_recalls(self.records, "phone battery", cutoff="2024-06-01")
        self.assertEqual([x["recall_number"] for x in result["evidence"]], ["A1"])
        self.assertEqual(result["evidence"][0]["product_match"], "UNVERIFIED")

    def test_no_supported_match_abstains(self):
        result = search_recalls(self.records, "toaster")
        self.assertEqual(result["status"], "ABSTAIN_NO_LEXICAL_MATCH")

    def test_mismatched_official_link_is_excluded(self):
        self.records.append({"RecallNumber": "BAD", "Title": "Phone battery recall", "Description": "Phone battery", "URL": "https://www.cpsc.gov/Recalls/crib-mattresses-entrapment", "LastPublishDate": "2024-01-01T00:00:00"})
        result = search_recalls(self.records, "phone battery")
        self.assertNotIn("BAD", [x["recall_number"] for x in result["evidence"]])

    def test_model_specific_review_abstains_on_generic_phone_matches(self):
        result = search_recalls(self.records, "phone battery", required_model="Pixel 10 Pro Fold")
        self.assertEqual(result["status"], "ABSTAIN_NO_EXACT_PRODUCT_MATCH")
        self.assertEqual(result["evidence"], [])

    def test_handset_only_screen_excludes_cases_and_toys(self):
        handset = {"RecallNumber": "H", "Title": "Samsung Recalls Galaxy Note7 Smartphones Due to Fire Hazard",
                   "Description": "Galaxy Note7 smartphone", "URL": "https://www.cpsc.gov/Recalls/2016/samsung-recalls-galaxy-note7-smartphones-due-to-fire-hazard",
                   "LastPublishDate": "2016-09-01"}
        case = {"RecallNumber": "C", "Title": "Phone Cases Recalled Due to Fire Hazard",
                "Description": "phone case", "URL": "https://www.cpsc.gov/Recalls/2016/phone-cases-recalled-due-to-fire-hazard",
                "LastPublishDate": "2016-09-01"}
        self.assertTrue(handset_notice_candidate(handset))
        self.assertFalse(handset_notice_candidate(case))
        result = search_recalls([handset, case], "phone fire", handset_only=True)
        self.assertEqual([x["recall_number"] for x in result["evidence"]], ["H"])


if __name__ == "__main__":
    unittest.main()
