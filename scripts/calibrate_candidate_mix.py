"""Run a hash-linked chronological input-mix monitor on the candidate index."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.drift_calibration import calibrate_candidate_mix


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-index", required=True, type=Path)
    parser.add_argument("--candidate-manifest", required=True, type=Path)
    parser.add_argument("--reference-end-year", required=True, type=int)
    parser.add_argument("--calibration-end-year", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    digest = hashlib.sha256(args.candidate_index.read_bytes()).hexdigest()
    manifest = json.loads(args.candidate_manifest.read_text(encoding="utf-8"))
    if digest != manifest["candidate_index_sha256"]:
        raise ValueError("Candidate index hash mismatch")
    rows = [json.loads(line) for line in args.candidate_index.read_text(encoding="utf-8").splitlines()]
    if len(rows) != manifest["candidate_records"]:
        raise ValueError("Candidate count mismatch")
    result = calibrate_candidate_mix(rows, reference_end_year=args.reference_end_year,
                                     calibration_end_year=args.calibration_end_year)
    result["candidate_index_sha256"] = digest
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in result.items() if key != "calibration_windows"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
