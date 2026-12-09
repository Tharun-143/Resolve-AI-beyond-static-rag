import unittest

from resolve_ai.splits import build_eligibility_splits


class EligibilitySplitTests(unittest.TestCase):
    def setUp(self):
        years = (2020, 2020, 2025, 2025, 2026, 2026, 2026)
        self.candidates = [
            {"source_record_id": str(i), "record_id": f"cpsc:{i}:snap",
             "group_id": f"g{i}", "published_at": f"{year}-03-01"}
            for i, year in enumerate(years, 1)
        ]
        self.annotations = [
            {"report_id": str(i), "human_eligible": "yes" if i % 2 else "no",
             "reviewer": "TA", "adjudication_status": "final"}
            for i in range(1, 7)
        ]

    def test_reviewed_subset_has_all_three_periods_and_accounting(self):
        result = build_eligibility_splits(self.candidates, self.annotations,
                                          "2024-12-31", "2025-12-31")
        self.assertEqual([len(result["partitions"][name]) for name in
                          ("train", "validation", "test")], [2, 2, 2])
        self.assertEqual(result["unreviewed_count"], 1)
        self.assertEqual(result["target"], "smartphone_handset_eligibility")

    def test_unfinalized_and_unresolved_labels_block_split(self):
        self.annotations[0]["adjudication_status"] = ""
        with self.assertRaisesRegex(ValueError, "final adjudication"):
            build_eligibility_splits(self.candidates, self.annotations,
                                     "2024-12-31", "2025-12-31")
        self.annotations[0]["adjudication_status"] = "final"
        self.annotations[0]["human_eligible"] = "uncertain"
        with self.assertRaisesRegex(ValueError, "Unresolved eligibility"):
            build_eligibility_splits(self.candidates, self.annotations,
                                     "2024-12-31", "2025-12-31")

    def test_duplicate_group_must_be_complete_and_in_one_period(self):
        self.candidates[6]["group_id"] = "g6"
        with self.assertRaisesRegex(ValueError, "cuts duplicate group"):
            build_eligibility_splits(self.candidates, self.annotations,
                                     "2024-12-31", "2025-12-31")
        self.candidates[6]["group_id"] = "g1"
        self.annotations.append({"report_id": "7", "human_eligible": "yes",
                                 "reviewer": "TA", "adjudication_status": "final"})
        with self.assertRaisesRegex(ValueError, "crosses chronological boundary"):
            build_eligibility_splits(self.candidates, self.annotations,
                                     "2024-12-31", "2025-12-31")

    def test_each_partition_needs_both_classes(self):
        self.annotations[4]["human_eligible"] = "no"
        with self.assertRaisesRegex(ValueError, "Both eligibility classes required in test"):
            build_eligibility_splits(self.candidates, self.annotations,
                                     "2024-12-31", "2025-12-31")


if __name__ == "__main__":
    unittest.main()
