import unittest

from resolve_ai.rag_evaluation import evaluate_reviewed_queries, expected_ids


class RAGEvaluationTests(unittest.TestCase):
    def test_answer_gate_and_metrics(self):
        self.assertEqual(expected_ids("BOTH"), {"16266", "17011"})
        with self.assertRaises(ValueError):
            expected_ids("MAYBE")
        records = [{"RecallNumber": "16266", "Title": "Samsung Recalls Galaxy Note7 Smartphones Due to Fire Hazard",
                    "Description": "Galaxy Note7 smartphones", "Products": [{"Name": "Galaxy Note7"}],
                    "URL": "https://www.cpsc.gov/Recalls/2016/samsung-recalls-galaxy-note7-smartphones-due-to-fire-hazard",
                    "LastPublishDate": "2016-10-27"}]
        cases = [{"id": "A", "query": "Galaxy Note7 fire", "model": "Galaxy Note7"},
                 {"id": "B", "query": "Pixel 7 Pro fire", "model": "Pixel 7 Pro"},
                 {"id": "C", "query": "unknown", "model": None}]
        result = evaluate_reviewed_queries(records, cases,
                                           {"A": "16266", "B": "NONE", "C": "UNSURE"})
        self.assertEqual(result["n_scored"], 2)
        self.assertEqual(result["n_unsure"], 1)
        self.assertEqual(result["mean_recall_at_3"], 1)
        self.assertEqual(result["unanswerable_abstention_rate"], 1)
        with self.assertRaisesRegex(ValueError, "every case"):
            evaluate_reviewed_queries(records, cases, {"A": "16266"})


if __name__ == "__main__":
    unittest.main()
