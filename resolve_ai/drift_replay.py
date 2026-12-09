"""Descriptive chronological replay of screened candidate metadata."""

from __future__ import annotations

from collections import Counter, defaultdict

from .monitoring import jensen_shannon


def replay_candidate_mix(rows: list[dict], reference_end_year: int,
                         min_window_records: int = 20) -> dict:
    if min_window_records < 1:
        raise ValueError("Minimum window support must be positive")
    windows = defaultdict(Counter)
    for row in rows:
        year = int(row["published_at"][:4])
        windows[year][row["candidate_stratum"]] += 1
    reference = Counter()
    for year, counts in windows.items():
        if year <= reference_end_year:
            reference.update(counts)
    if sum(reference.values()) < min_window_records:
        raise ValueError("Reference period has insufficient screened records")
    results = []
    for year in sorted(windows):
        current = windows[year]
        support = sum(current.values())
        results.append({"year": year, "screened_records": support,
                        "stratum_counts": dict(sorted(current.items())),
                        "js_divergence_bits": round(jensen_shannon(reference, current), 6)
                        if year > reference_end_year and support >= min_window_records else None,
                        "status": "DESCRIPTIVE_ONLY" if year > reference_end_year and support >= min_window_records
                        else "REFERENCE_OR_INSUFFICIENT_SUPPORT"})
    return {"status": "SCREENED_CANDIDATE_MIX_REPLAY", "reference_end_year": reference_end_year,
            "reference_records": sum(reference.values()),
            "reference_counts": dict(sorted(reference.items())),
            "min_window_records": min_window_records, "windows": results,
            "interpretation": "Jensen-Shannon divergence describes broad candidate-stratum mix only. It does not establish smartphone prevalence, concept drift, accuracy loss, or alarm quality."}
