import unittest

from resolve_ai.experiments import evaluate_baselines, validate_split
from resolve_ai.freeze import freeze_proposal


def fixture_split():
    def row(rid, group, published, label):
        return {"source_record_id": rid, "group_id": group, "published_at": published,
                "hazard_label": label}
    return {"status": "READY_FOR_REVIEW", "train_end": "2020-12-31",
            "validation_end": "2022-12-31", "partitions": {
                "train": [row("A", "g1", "2020-01-01", "thermal"),
                          row("B", "g2", "2020-02-01", "breakage")],
                "validation": [row("C", "g3", "2022-01-01", "thermal")],
                "test": [row("D", "g4", "2024-01-01", "breakage")],
            }}


class ExperimentTests(unittest.TestCase):
    def test_development_uses_validation_and_does_not_require_test_text(self):
        result = evaluate_baselines(fixture_split(), ["thermal", "breakage"],
                                    {"A": "phone became hot", "B": "screen cracked",
                                     "C": "phone hot again"})
        self.assertEqual(result["evaluation_partition"], "validation")
        self.assertEqual(result["phase"], "DEVELOPMENT_VALIDATION")
        self.assertNotIn("phone hot again", str(result))

    def test_final_test_requires_frozen_split(self):
        with self.assertRaisesRegex(ValueError, "FROZEN"):
            evaluate_baselines(fixture_split(), ["thermal", "breakage"], {}, final=True)

    def test_group_leakage_and_date_misplacement_are_rejected(self):
        split = fixture_split()
        split["partitions"]["validation"][0]["group_id"] = "g1"
        with self.assertRaisesRegex(ValueError, "group crosses"):
            validate_split(split, ["thermal", "breakage"])
        split = fixture_split()
        split["partitions"]["validation"][0]["published_at"] = "2024-01-01"
        with self.assertRaisesRegex(ValueError, "wrong chronological"):
            validate_split(split, ["thermal", "breakage"])

    def test_explicit_freeze_unlocks_final_test(self):
        split = freeze_proposal(fixture_split(), ["thermal", "breakage"],
                                "TA", "Class and date support reviewed")
        self.assertEqual(split["status"], "FROZEN")
        result = evaluate_baselines(split, ["thermal", "breakage"],
                                    {"A": "phone hot", "B": "screen cracked",
                                     "D": "cracked screen"}, final=True)
        self.assertEqual(result["evaluation_partition"], "test")
        self.assertNotIn("cracked screen", str(result))

    def test_freeze_requires_review_note(self):
        with self.assertRaisesRegex(ValueError, "approval note"):
            freeze_proposal(fixture_split(), ["thermal", "breakage"], "TA", "")

    def test_eligibility_target_uses_its_own_label_field(self):
        split = fixture_split()
        split["target"] = "smartphone_handset_eligibility"
        for rows in split["partitions"].values():
            for row in rows:
                row["eligibility_label"] = (
                    "smartphone" if row.pop("hazard_label") == "thermal" else "not_smartphone"
                )
        labels = ["smartphone", "not_smartphone"]
        result = evaluate_baselines(split, labels,
                                    {"A": "iPhone phone", "B": "charging cable",
                                     "C": "Galaxy handset"})
        self.assertEqual(result["evaluation_partition"], "validation")
        self.assertEqual(result["train_class_counts"], {"smartphone": 1,
                                                         "not_smartphone": 1})


if __name__ == "__main__":
    unittest.main()
