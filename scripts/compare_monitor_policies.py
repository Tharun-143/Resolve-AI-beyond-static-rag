"""Compare no, simple, and calibrated monitoring in a controlled input shift."""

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
    if descriptive["candidate_index_sha256"] != calibrated["candidate_index_sha256"]:
        raise ValueError("Different candidate snapshots")
    reference = Counter(descriptive["reference_counts"])
    observed = [(str(row["year"]), Counter(row["stratum_counts"]), False)
                for row in descriptive["windows"] if row["year"] in (2025, 2026)]
    shifted = Counter({"telephone_type_without_keyword": 60})
    windows = observed + [("injected_1", shifted, True), ("injected_2", shifted, True)]
    policies = {
        "no_monitoring": None,
        "simple_fixed_threshold": DistributionMonitor(reference, threshold=0.05,
                                                      min_current=20, persistence=1),
        "historically_calibrated": DistributionMonitor(reference,
                                                        threshold=calibrated["threshold_js_bits"],
                                                        min_current=calibrated["min_window_records"],
                                                        persistence=calibrated["persistence"]),
    }
    results = {}
    for name, monitor in policies.items():
        statuses = [monitor.observe(counts)["status"] if monitor else "NO_MONITOR"
                    for _, counts, _ in windows]
        alarm_indices = [i for i, status in enumerate(statuses) if status == "DISTRIBUTION_ALARM"]
        first_injected = next(i for i, (_, _, injected) in enumerate(windows) if injected)
        detected = next((i for i in alarm_indices if i >= first_injected), None)
        results[name] = {"statuses": dict(zip([row[0] for row in windows], statuses)),
                         "alarms_before_injection": sum(i < first_injected for i in alarm_indices),
                         "known_injection_detected": detected is not None,
                         "detection_delay_windows_after_first_injection":
                             detected - first_injected if detected is not None else None}
    report = {"status": "CONTROLLED_MONITOR_POLICY_COMPARISON",
              "policies": {"no_monitoring": "Never observes or alarms",
                           "simple_fixed_threshold": "JS > 0.05, support >= 20, persistence 1; illustrative fixed rule",
                           "historically_calibrated": calibrated["threshold_rule"] + ", persistence 2"},
              "results": results,
              "provenance": {"descriptive_sha256": digest(args.descriptive),
                             "calibrated_sha256": digest(args.calibrated)},
              "limitation": "Two observed windows and two artificial shifted windows. Alarm counts here are not population false-alarm rates; the fixed 0.05 rule is illustrative."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report["results"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
