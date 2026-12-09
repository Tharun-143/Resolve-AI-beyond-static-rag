import json
import unittest
from pathlib import Path

from resolve_ai.rag_v2 import answer_from_recalls_v2


ROOT = Path(__file__).resolve().parents[1]
RECALLS = ROOT / "data/raw/cpsc_recalls/20261026T174241Z/recalls.json"


class RAGV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = json.loads(RECALLS.read_text(encoding="utf-8"))

    def test_detail_rules_from_first_review_are_regressions(self):
        cases = [
            ("My Galaxy Note7 gets hot while charging", []),
            ("I got a replacement Galaxy Note7", ["17011"]),
            ("My Galaxy Note7 has a green battery icon", ["17011"]),
        ]
        for query, expected in cases:
            with self.subTest(query=query):
                response = answer_from_recalls_v2(self.records, query, model="Galaxy Note7")
                self.assertEqual([citation["recall_number"] for citation in response["citations"]], expected)


if __name__ == "__main__":
    unittest.main()
