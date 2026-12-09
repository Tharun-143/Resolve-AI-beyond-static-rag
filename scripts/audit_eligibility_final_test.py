"""Check that final-test results follow the earlier frozen validation choice."""

import argparse
import hashlib
import json
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--validation", required=True, type=Path)
    parser.add_argument("--test", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    policy = json.loads(args.policy.read_text(encoding="utf-8"))
    validation = json.loads(args.validation.read_text(encoding="utf-8"))
    test = json.loads(args.test.read_text(encoding="utf-8"))
    if policy["status"] != "FROZEN_BEFORE_TEST" or policy["selected_model"] not in test:
        raise ValueError("No frozen selected model")
    if policy["validation_sha256"] != sha256(args.validation):
        raise ValueError("Validation report changed after model selection")
    if (validation["phase"], test["phase"]) != ("DEVELOPMENT_VALIDATION", "FINAL_TEST"):
        raise ValueError("Wrong evaluation phases")
    if policy["split_sha256"] != test["provenance"]["split_sha256"]:
        raise ValueError("Test split differs from selected policy")
    if args.policy.stat().st_mtime_ns > args.test.stat().st_mtime_ns:
        raise ValueError("Model policy was written after the final test")
    report = {
        "status": "PASS",
        "selected_model": policy["selected_model"],
        "selected_validation_macro_f1": validation[policy["selected_model"]]["macro_f1"],
        "selected_final_test_macro_f1": test[policy["selected_model"]]["macro_f1"],
        "selected_final_test_accuracy": test[policy["selected_model"]]["accuracy"],
        "final_test_n": test["evaluation_rows"],
        "policy_sha256": sha256(args.policy),
        "test_sha256": sha256(args.test),
        "limitation": "Selected challenge sample with one human reviewer; not population accuracy.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
