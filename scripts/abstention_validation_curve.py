"""Explore classifier quality/coverage on validation without changing its test policy."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.baselines import TfidfCentroidBaseline, macro_f1
from resolve_ai.experiments import load_incident_texts, validate_split


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", required=True, type=Path)
    parser.add_argument("--artifact", required=True, type=Path)
    parser.add_argument("--artifact-manifest", required=True, type=Path)
    parser.add_argument("--source-zip", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    split = json.loads(args.split.read_text(encoding="utf-8"))
    artifact = json.loads(args.artifact.read_text(encoding="utf-8"))
    manifest = json.loads(args.artifact_manifest.read_text(encoding="utf-8"))
    if (manifest["sha256"] != digest(args.artifact)
            or artifact["provenance"]["split_sha256"] != digest(args.split)
            or artifact["provenance"]["source_zip_sha256"] != digest(args.source_zip)):
        raise ValueError("Frozen model provenance mismatch")
    labels = ["smartphone", "not_smartphone"]
    validate_split(split, labels, final=True)
    rows = split["partitions"]["validation"]
    texts = load_incident_texts(args.source_zip, {row["source_record_id"] for row in rows})
    model = TfidfCentroidBaseline()
    model.idf = artifact["idf"]
    model.labels = artifact["labels"]
    model.centroids = artifact["centroids"]
    outputs = [model.predict_one(texts[row["source_record_id"]]) for row in rows]
    truth = [row["eligibility_label"] for row in rows]
    curve = []
    for threshold in (0.0, 0.01, 0.02, 0.04, 0.06):
        predicted = []
        for output in outputs:
            scores = output["cosine_scores"]
            margin = abs(scores["smartphone"] - scores["not_smartphone"])
            predicted.append(output["label"] if margin > threshold else None)
        covered = [(y, p) for y, p in zip(truth, predicted) if p is not None]
        curve.append({"margin_threshold": threshold,
                      "covered": len(covered), "abstained": len(rows) - len(covered),
                      "coverage": len(covered) / len(rows),
                      "accuracy_on_covered": sum(y == p for y, p in covered) / len(covered)
                      if covered else None,
                      "macro_f1_counting_abstentions_as_errors": macro_f1(truth, predicted, labels)["macro_f1"]})
    report = {"status": "EXPLORATORY_VALIDATION_ABSTENTION_CURVE",
              "selected_test_policy": "Abstain only when both cosine scores are zero; no margin threshold was promoted",
              "validation_n": len(rows), "curve": curve,
              "provenance": {"split_sha256": digest(args.split),
                             "artifact_sha256": digest(args.artifact),
                             "source_zip_sha256": digest(args.source_zip)},
              "limitation": "Only 19 selected validation cases; post hoc exploratory thresholds. No test-set tuning or calibrated probability claim."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report["curve"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
