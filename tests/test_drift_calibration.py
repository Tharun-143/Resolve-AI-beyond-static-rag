import unittest

from resolve_ai.drift_calibration import calibrate_candidate_mix


def rows(year: int, left: int, right: int) -> list[dict]:
    return ([{"published_at": f"{year}-01-01", "candidate_stratum": "left"}] * left
            + [{"published_at": f"{year}-01-01", "candidate_stratum": "right"}] * right)


class DriftCalibrationTests(unittest.TestCase):
    def test_calibration_never_uses_future_windows(self):
        history = (rows(2011, 10, 10) + rows(2012, 10, 10)
                   + rows(2013, 11, 9) + rows(2014, 9, 11) + rows(2015, 10, 10))
        one = calibrate_candidate_mix(history + rows(2016, 20, 0),
                                      reference_end_year=2012, calibration_end_year=2015)
        two = calibrate_candidate_mix(history + rows(2016, 20, 0) + rows(2017, 20, 0),
                                      reference_end_year=2012, calibration_end_year=2015)
        self.assertEqual(one["threshold_js_bits"], two["threshold_js_bits"])
        self.assertEqual(one["evaluation_windows"][0]["status"], "WATCH")
        self.assertEqual(two["evaluation_windows"][1]["status"], "DISTRIBUTION_ALARM")


if __name__ == "__main__":
    unittest.main()
