import unittest

from app.server import classify_payload, evidence_payload, program_payload, render_html, status_payload


class AppTests(unittest.TestCase):
    def test_classifier_uses_frozen_artifact_and_rejects_bad_input(self):
        result = classify_payload("Samsung Galaxy Note7 smartphone battery overheated")
        self.assertEqual(result["label"], "smartphone")
        self.assertIn("not calibrated probabilities", result["score_note"])
        self.assertTrue(result["top_contributing_terms"])
        self.assertNotIn("my", {item["term"] for item in result["top_contributing_terms"]})
        with self.assertRaises(ValueError):
            classify_payload(" ")
        with self.assertRaises(ValueError):
            classify_payload(123)

    def test_manufacturer_program_is_separate_from_recall(self):
        result = program_payload("Pixel 7a swollen battery", "Pixel 7a")
        self.assertTrue(result["citations"])
        self.assertTrue(all(item["source_type"] == "MANUFACTURER_SERVICE_PROGRAM"
                            for item in result["citations"]))
        self.assertEqual(program_payload("Pixel 4a battery", "Pixel 4a 5G")["citations"], [])

    def test_saved_snapshot_evidence_requires_model_and_has_citations(self):
        self.assertEqual(evidence_payload("phone fire")["citations"], [])
        result = evidence_payload("Galaxy Note7 fire", model="Galaxy Note7")
        self.assertEqual({item["recall_number"] for item in result["citations"]},
                         {"16266", "17011"})
        self.assertEqual(evidence_payload("Galaxy Note7 hot while charging",
                                          model="Galaxy Note7")["citations"], [])
        self.assertEqual(status_payload()["rag_source_smoke_status"], "PASS")

    def test_dashboard_escapes_query_and_keeps_labels_qualified(self):
        status = {"title": "Research", "snapshot_date": "2026-10-26", "incident_rows": 70000,
                  "screened_candidates": 1065, "weak_eligibility_counts": {"yes": 378, "uncertain": 413},
                  "replay_windows": 16, "valid_fallback_status": "SAFE_FALLBACK_RESPONSE",
                  "rejected_fallback_status": "NEEDS_HUMAN_REVIEW"}
        body = render_html(status, '<script>alert(1)</script>')
        self.assertNotIn('<script>alert(1)</script>', body)
        self.assertIn('AI-suggested smartphones, unverified', body)
        self.assertIn('not measured', body)
        self.assertIn('RESOLVE AI · Investigation Lab', body)
        self.assertIn('/static/lab.js', body)


if __name__ == "__main__":
    unittest.main()
