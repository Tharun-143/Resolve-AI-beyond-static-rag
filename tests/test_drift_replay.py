import unittest

from resolve_ai.drift_replay import replay_candidate_mix


class DriftReplayTests(unittest.TestCase):
    def test_replay_reports_descriptive_change_without_accuracy_claim(self):
        rows = [{"published_at": "2020-01-01", "candidate_stratum": "a"} for _ in range(4)]
        rows += [{"published_at": "2021-01-01", "candidate_stratum": "b"} for _ in range(4)]
        result = replay_candidate_mix(rows, 2020, min_window_records=3)
        self.assertEqual(result["windows"][1]["js_divergence_bits"], 1.0)
        self.assertIn("does not establish", result["interpretation"])

    def test_small_window_has_no_statistic(self):
        rows = [{"published_at": "2020-01-01", "candidate_stratum": "a"} for _ in range(4)]
        rows.append({"published_at": "2021-01-01", "candidate_stratum": "b"})
        result = replay_candidate_mix(rows, 2020, min_window_records=3)
        self.assertIsNone(result["windows"][1]["js_divergence_bits"])


if __name__ == "__main__":
    unittest.main()
