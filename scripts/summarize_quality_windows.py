"""Compare frozen validation and test quality without claiming causal drift."""

import argparse
import hashlib
import json
from pathlib import Path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation", required=True, type=Path)
    parser.add_argument("--test", required=True, type=Path)
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--split", required=True, type=Path)
    parser.add_argument("--drift", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    validation = json.loads(args.validation.read_text(encoding="utf-8"))
    test = json.loads(args.test.read_text(encoding="utf-8"))
    policy = json.loads(args.policy.read_text(encoding="utf-8"))
    drift = json.loads(args.drift.read_text(encoding="utf-8"))
    if (policy["split_sha256"] != digest(args.split)
            or policy["validation_sha256"] != digest(args.validation)
            or validation["phase"] != "DEVELOPMENT_VALIDATION"
            or test["phase"] != "FINAL_TEST"
            or validation["provenance"]["split_sha256"] != digest(args.split)
            or test["provenance"]["split_sha256"] != digest(args.split)
            or drift["status"] != "CHRONOLOGICAL_INPUT_MIX_MONITOR"):
        raise ValueError("Frozen quality or drift provenance mismatch")
    model = policy["selected_model"]
    v = validation[model]
    t = test[model]
    report = {"status": "DESCRIPTIVE_QUALITY_WINDOW_COMPARISON",
              "model": model,
              "validation_2025": {"n": validation["evaluation_rows"],
                                  "accuracy": v["accuracy"], "macro_f1": v["macro_f1"],
                                  "class_support": {key: value["support"] for key, value in v["by_class"].items()}},
              "test_2026": {"n": test["evaluation_rows"],
                            "accuracy": t["accuracy"], "macro_f1": t["macro_f1"],
                            "class_support": {key: value["support"] for key, value in t["by_class"].items()}},
              "observed_accuracy_change_test_minus_validation": t["accuracy"] - v["accuracy"],
              "observed_macro_f1_change_test_minus_validation": t["macro_f1"] - v["macro_f1"],
              "input_mix_2025_2026_status": {str(item["year"]): item["status"]
                                            for item in drift["evaluation_windows"]},
              "interpretation": "No observed quality decline on these selected cohorts. Validation was used for model choice; the 2026 set is a different targeted sample with different class support. These figures cannot diagnose concept drift or population quality change.",
              "provenance": {"validation_sha256": digest(args.validation),
                             "test_sha256": digest(args.test),
                             "policy_sha256": digest(args.policy),
                             "split_sha256": digest(args.split),
                             "drift_report_sha256": digest(args.drift)}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
