import unittest

from resolve_ai.baselines import MajorityBaseline, TfidfCentroidBaseline, TfidfLogisticBaseline, macro_f1


class BaselineTests(unittest.TestCase):
    def test_logistic_learns_binary_signal_without_validation_vocabulary(self):
        model = TfidfLogisticBaseline("smartphone", l2=0.01).fit(
            ["iphone handset", "galaxy handset", "charger cable", "battery pack"],
            ["smartphone", "smartphone", "not_smartphone", "not_smartphone"])
        self.assertNotIn("unseen", model.idf)
        self.assertEqual(model.predict(["iphone handset", "charger cable"]),
                         ["smartphone", "not_smartphone"])
        self.assertTrue(all(0 <= p <= 1 for p in model.predict_proba(["unseen"])))

    def test_tfidf_vocabulary_is_train_only(self):
        model = TfidfCentroidBaseline().fit(
            ["phone overheated while charging", "screen cracked after fall"],
            ["thermal", "breakage"])
        self.assertNotIn("unseen", model.idf)
        result = model.predict_one("unseen unrelated tokens")
        self.assertTrue(result["all_zero_scores"])
        self.assertIsNone(result["label"])
        self.assertNotIn("unseen", model.idf)
        self.assertNotIn("probability", result)

    def test_majority_and_metric_include_all_declared_classes(self):
        model = MajorityBaseline().fit(["thermal", "thermal", "breakage"])
        predicted = model.predict(["a", "b"])
        self.assertEqual(predicted, ["thermal", "thermal"])
        score = macro_f1(["thermal", "breakage"], predicted,
                         ["thermal", "breakage", "electrical"])
        self.assertEqual(score["by_class"]["electrical"]["support"], 0)
        self.assertAlmostEqual(score["macro_f1"], 2 / 9)


if __name__ == "__main__":
    unittest.main()
