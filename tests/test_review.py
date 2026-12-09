import csv
import unittest
import uuid
from pathlib import Path

from resolve_ai.review import append_decision, export_review, progress


class ReviewTests(unittest.TestCase):
    def setUp(self):
        safe_parent = Path(__file__).resolve().parent / ".tmp"
        safe_parent.mkdir(exist_ok=True)
        prefix = uuid.uuid4().hex
        self.queue = safe_parent / f"{prefix}_queue.csv"
        self.log = safe_parent / f"{prefix}_decisions.jsonl"
        self.premature = safe_parent / f"{prefix}_premature.csv"
        self.final = safe_parent / f"{prefix}_final.csv"
        self.addCleanup(self.cleanup_files)
        with self.queue.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["report_id", "stratum", "human_eligible"])
            writer.writeheader()
            writer.writerows([{"report_id": "A", "stratum": "s1", "human_eligible": ""},
                              {"report_id": "B", "stratum": "s2", "human_eligible": ""}])

    def cleanup_files(self):
        for path in (self.queue, self.log, self.premature, self.final):
            if path.exists():
                path.unlink()

    def test_append_only_progress_and_final_export_gate(self):
        append_decision(self.queue, self.log, "A", {
            "human_eligible": "yes", "reviewer": "TA", "adjudication_status": "final"})
        self.assertEqual(progress(self.queue, self.log)["remaining"], 1)
        with self.assertRaisesRegex(ValueError, "All queue rows"):
            export_review(self.queue, self.log, self.premature, True)
        self.assertFalse(self.premature.exists())
        append_decision(self.queue, self.log, "B", {
            "human_eligible": "no", "exclusion_reason": "accessory",
            "reviewer": "TA", "adjudication_status": "final"})
        result = export_review(self.queue, self.log, self.final, True)
        self.assertEqual(result["status"], "COMPLETE_FINAL")
        self.assertEqual(len(self.log.read_text().splitlines()), 2)

    def test_queue_hash_prevents_reusing_log_after_queue_change(self):
        append_decision(self.queue, self.log, "A", {"human_eligible": "uncertain",
                        "exclusion_reason": "ambiguous_role", "reviewer": "TA"})
        self.queue.write_text(self.queue.read_text() + "C,s3,\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "does not match this queue"):
            progress(self.queue, self.log)

    def test_invalid_decision_is_not_written(self):
        with self.assertRaisesRegex(ValueError, "Only resolved"):
            append_decision(self.queue, self.log, "A", {
                "human_eligible": "uncertain", "exclusion_reason": "ambiguous_role",
                "reviewer": "TA", "adjudication_status": "final"})
        self.assertFalse(self.log.exists())


if __name__ == "__main__":
    unittest.main()
