"""Check the deployed weights against the frozen held-back test result."""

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
    parser.add_argument("--artifact", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--split", required=True, type=Path)
    parser.add_argument("--source-zip", required=True, type=Path)
    parser.add_argument("--final-result", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    model_manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    artifact = json.loads(args.artifact.read_text(encoding="utf-8"))
    split = json.loads(args.split.read_text(encoding="utf-8"))
    final = json.loads(args.final_result.read_text(encoding="utf-8"))
    if (model_manifest["sha256"] != digest(args.artifact)
            or artifact["provenance"]["split_sha256"] != digest(args.split)
            or artifact["provenance"]["source_zip_sha256"] != digest(args.source_zip)):
        raise ValueError("Classifier artifact provenance mismatch")
    labels = ["smartphone", "not_smartphone"]
    validate_split(split, labels, final=True)
    rows = split["partitions"]["test"]
    texts = load_incident_texts(args.source_zip, {row["source_record_id"] for row in rows})
    model = TfidfCentroidBaseline()
    model.idf = artifact["idf"]
    model.labels = artifact["labels"]
    model.centroids = artifact["centroids"]
    predictions = model.predict([texts[row["source_record_id"]] for row in rows])
    metrics = macro_f1([row["eligibility_label"] for row in rows], predictions, labels)
    passed = (metrics["n"] == final["evaluation_rows"]
              and abs(metrics["accuracy"] - final["tfidf_centroid"]["accuracy"]) < 1e-12
              and abs(metrics["macro_f1"] - final["tfidf_centroid"]["macro_f1"]) < 1e-12
              and metrics["coverage"] == final["tfidf_centroid"]["coverage"])
    report = {"status": "PASS" if passed else "FAIL",
              "artifact_sha256": digest(args.artifact),
              "split_sha256": digest(args.split),
              "final_result_sha256": digest(args.final_result),
              "test_n": metrics["n"], "accuracy": metrics["accuracy"],
              "macro_f1": metrics["macro_f1"], "coverage": metrics["coverage"],
              "note": "Aggregate comparison only; no source narratives or row-level predictions saved."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
