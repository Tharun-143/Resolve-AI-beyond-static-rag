"""Inject a known categorical shift to check alarm persistence and delay."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from resolve_ai.monitoring import DistributionMonitor


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--descriptive", required=True, type=Path)
    parser.add_argument("--calibrated", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    descriptive = json.loads(args.descriptive.read_text(encoding="utf-8"))
    calibrated = json.loads(args.calibrated.read_text(encoding="utf-8"))
    if (descriptive["candidate_index_sha256"] != calibrated["candidate_index_sha256"]
            or descriptive["reference_end_year"] != calibrated["reference_end_year"]):
        raise ValueError("Drift replay source or reference mismatch")
    monitor = DistributionMonitor(Counter(descriptive["reference_counts"]),
                                  threshold=calibrated["threshold_js_bits"],
                                  min_current=calibrated["min_window_records"],
                                  persistence=calibrated["persistence"])
    observed = []
    for window in descriptive["windows"]:
        if window["year"] in (2025, 2026):
            result = monitor.observe(Counter(window["stratum_counts"]))
            observed.append({"window": str(window["year"]), "injected": False,
                             "support": window["screened_records"],
                             "status": result["status"], "statistic": round(result["statistic"], 6)})
    # Two same-size artificial windows with every record moved to one known stratum.
    injected_counts = Counter({"telephone_type_without_keyword": 60})
    for i in (1, 2):
        result = monitor.observe(injected_counts)
        observed.append({"window": f"injected_{i}", "injected": True,
                         "support": 60, "status": result["status"],
                         "statistic": round(result["statistic"], 6)})
    false_alarms = sum(row["status"] == "DISTRIBUTION_ALARM" for row in observed if not row["injected"])
    detected = next((i for i, row in enumerate(observed) if row["injected"]
                     and row["status"] == "DISTRIBUTION_ALARM"), None)
    first_injected = next(i for i, row in enumerate(observed) if row["injected"])
    report = {"status": "CONTROLLED_DRIFT_INJECTION_DEMO",
              "fault": "Two artificial 60-record windows concentrated in one candidate stratum",
              "windows": observed,
              "observed_false_alarms_before_injection": false_alarms,
              "observed_real_windows_before_injection": sum(not row["injected"] for row in observed),
              "known_injection_detected": detected is not None,
              "detection_delay_windows_after_first_injection": detected - first_injected if detected is not None else None,
              "provenance": {"descriptive_sha256": digest(args.descriptive),
                             "calibrated_sha256": digest(args.calibrated)},
              "limitation": "Artificial input-mix fault only. Zero alarms in two observed windows is not an estimated false-alarm rate. Detection does not establish concept drift or quality loss."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2))
    return 0 if report["known_injection_detected"] and false_alarms == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
