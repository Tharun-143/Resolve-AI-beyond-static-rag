"""Freeze a validation-only model choice before opening the final test."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    validation = json.loads(args.validation.read_text(encoding="utf-8"))
    if validation.get("phase") != "DEVELOPMENT_VALIDATION" or validation.get("evaluation_partition") != "validation":
        raise ValueError("Expected validation-only results")
    if validation.get("train_rows") != 62 or validation.get("evaluation_rows") != 19:
        raise ValueError("Unexpected reviewed split size")
    names = ["majority", "tfidf_centroid", "tfidf_logistic"]
    scores = {name: validation[name]["macro_f1"] for name in names}
    selected = max(names, key=lambda name: (scores[name], -names.index(name)))
    policy = {
        "status": "FROZEN_BEFORE_TEST",
        "target": "smartphone_handset_eligibility",
        "selected_model": selected,
        "selection_metric": "validation_macro_f1",
        "validation_scores": scores,
        "abstention_policy": "tfidf_centroid abstains only when both cosine scores are zero",
        "probability_calibration": "Not applicable to selected cosine classifier; scores must not be reported as probabilities",
        "limitation": "One human reviewer; small stratified challenge validation set; no population accuracy claim",
        "validation_sha256": sha256(args.validation),
        "split_sha256": validation["provenance"]["split_sha256"],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(policy, stream, indent=2)
        stream.write("\n")
    print(json.dumps(policy, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
