"""Chronological candidate-mix alarm calibration without outcome claims."""

from __future__ import annotations

from collections import Counter

from .monitoring import jensen_shannon


def calibrate_candidate_mix(rows: list[dict], *, reference_end_year: int,
                            calibration_end_year: int, min_window_records: int = 20,
                            persistence: int = 2) -> dict:
    """Fit a conservative historical envelope, then replay later years only."""
    if (reference_end_year >= calibration_end_year or min_window_records < 1
            or persistence < 1):
        raise ValueError("Invalid chronological periods or monitor settings")
    windows: dict[int, Counter] = {}
    for row in rows:
        year = int(row["published_at"][:4])
        windows.setdefault(year, Counter())[row["candidate_stratum"]] += 1
    reference = Counter()
    for year, counts in windows.items():
        if year <= reference_end_year:
            reference.update(counts)
    if sum(reference.values()) < min_window_records:
        raise ValueError("Insufficient reference support")
    calibration = []
    for year in sorted(windows):
        if reference_end_year < year <= calibration_end_year:
            counts = windows[year]
            if sum(counts.values()) >= min_window_records:
                calibration.append({"year": year, "support": sum(counts.values()),
                                    "js_divergence_bits": jensen_shannon(reference, counts)})
    if len(calibration) < 3:
        raise ValueError("At least three supported calibration windows are required")
    threshold = max(item["js_divergence_bits"] for item in calibration)
    consecutive = 0
    evaluation = []
    for year in sorted(windows):
        if year <= calibration_end_year:
            continue
        counts = windows[year]
        support = sum(counts.values())
        if support < min_window_records:
            consecutive = 0
            evaluation.append({"year": year, "support": support,
                               "js_divergence_bits": None, "status": "INSUFFICIENT_SUPPORT"})
            continue
        divergence = jensen_shannon(reference, counts)
        consecutive = consecutive + 1 if divergence > threshold else 0
        status = ("DISTRIBUTION_ALARM" if consecutive >= persistence else
                  "WATCH" if consecutive else "NORMAL")
        evaluation.append({"year": year, "support": support,
                           "js_divergence_bits": round(divergence, 6),
                           "status": status, "consecutive_above_threshold": consecutive})
    return {"status": "CHRONOLOGICAL_INPUT_MIX_MONITOR",
            "reference_end_year": reference_end_year,
            "calibration_end_year": calibration_end_year,
            "reference_support": sum(reference.values()),
            "calibration_windows": [{**item, "js_divergence_bits": round(item["js_divergence_bits"], 6)}
                                    for item in calibration],
            "threshold_rule": "Maximum supported annual JS divergence in calibration years; strict greater-than alarm",
            "threshold_js_bits": round(threshold, 6),
            "min_window_records": min_window_records, "persistence": persistence,
            "evaluation_windows": evaluation,
            "limitation": "Broad screened-candidate strata only. No verified drift-event dates, false-alarm rate, detection delay, smartphone prevalence, or accuracy-loss claim."}
