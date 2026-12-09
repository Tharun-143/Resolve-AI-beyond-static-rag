import unittest

from resolve_ai.splits import build_splits


class SplitTests(unittest.TestCase):
    def setUp(self):
        self.candidates = [
            {"source_record_id": str(i), "record_id": f"cpsc:{i}:snap", "group_id": f"g{i}",
             "published_at": f"{year}-01-01"}
            for i, year in enumerate((2020, 2022, 2024), 1)
        ]
        self.annotations = [
            {"report_id": str(i), "human_eligible": "yes", "reviewer": "A",
             "adjudication_status": "final", "hazard_label": "thermal", "exclusion_reason": ""}
            for i in range(1, 4)
        ]
        self.taxonomy = {"status": "FROZEN", "labels": ["thermal"]}

    def test_unreviewed_rows_block_split(self):
        self.annotations[0]["human_eligible"] = ""
        with self.assertRaisesRegex(ValueError, "Unresolved eligibility"):
            build_splits(self.candidates, self.annotations, self.taxonomy, "2021-12-31", "2023-12-31")

    def test_group_leakage_blocks_split(self):
        self.candidates[1]["group_id"] = self.candidates[0]["group_id"]
        with self.assertRaisesRegex(ValueError, "crosses chronological boundary"):
            build_splits(self.candidates, self.annotations, self.taxonomy, "2021-12-31", "2023-12-31")

    def test_valid_chronological_split(self):
        result = build_splits(self.candidates, self.annotations, self.taxonomy, "2021-12-31", "2023-12-31")
        self.assertEqual([len(result["partitions"][s]) for s in ("train", "validation", "test")], [1, 1, 1])
        self.assertEqual(result["eligible_count"], 3)

    def test_taxonomy_must_be_frozen(self):
        self.taxonomy["status"] = "DRAFT"
        with self.assertRaisesRegex(ValueError, "FROZEN"):
            build_splits(self.candidates, self.annotations, self.taxonomy, "2021-12-31", "2023-12-31")

    def test_explicit_reviewed_subset_tracks_unreviewed_records(self):
        self.candidates.append({"source_record_id": "4", "record_id": "cpsc:4:snap",
                                "group_id": "g4", "published_at": "2024-06-01"})
        with self.assertRaisesRegex(ValueError, "cover every candidate"):
            build_splits(self.candidates, self.annotations, self.taxonomy, "2021-12-31", "2023-12-31")
        result = build_splits(self.candidates, self.annotations, self.taxonomy,
                              "2021-12-31", "2023-12-31", allow_reviewed_subset=True)
        self.assertEqual(result["review_scope"], "REVIEWED_SUBSET")
        self.assertEqual((result["reviewed_count"], result["unreviewed_count"]), (3, 1))

    def test_reviewed_subset_cannot_cut_a_duplicate_group(self):
        self.candidates.append({"source_record_id": "4", "record_id": "cpsc:4:snap",
                                "group_id": "g3", "published_at": "2024-06-01"})
        with self.assertRaisesRegex(ValueError, "cuts duplicate group"):
            build_splits(self.candidates, self.annotations, self.taxonomy,
                         "2021-12-31", "2023-12-31", allow_reviewed_subset=True)


if __name__ == "__main__":
    unittest.main()
