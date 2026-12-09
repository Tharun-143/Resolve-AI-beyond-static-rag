"""Train the frozen selected classifier on train records only and save its weights."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.baselines import TfidfCentroidBaseline
from resolve_ai.experiments import load_incident_texts, validate_split

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", required=True, type=Path)
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--source-zip", required=True, type=Path)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    split = json.loads(args.split.read_text(encoding="utf-8"))
    policy = json.loads(args.policy.read_text(encoding="utf-8"))
    manifest = json.loads(args.source_manifest.read_text(encoding="utf-8"))
    if (split.get("status") != "FROZEN"
            or split.get("target") != "smartphone_handset_eligibility"
            or policy.get("status") != "FROZEN_BEFORE_TEST"
            or policy.get("selected_model") != "tfidf_centroid"
            or policy.get("split_sha256") != digest(args.split)
            or manifest.get("sha256") != digest(args.source_zip)):
        raise ValueError("Frozen split, model policy, or official source mismatch")
    validate_split(split, ["smartphone", "not_smartphone"], final=True)
    rows = split["partitions"]["train"]
    texts = load_incident_texts(args.source_zip, {row["source_record_id"] for row in rows})
    model = TfidfCentroidBaseline().fit(
        [texts[row["source_record_id"]] for row in rows],
        [row["eligibility_label"] for row in rows])
    artifact = {"status": "TRAINED_FROM_FROZEN_TRAIN_PARTITION",
                "target": "smartphone_handset_eligibility",
                "model": "tfidf_centroid",
                "train_n": len(rows),
                "labels": model.labels,
                "idf": model.idf,
                "centroids": model.centroids,
                "abstention_policy": "both cosine scores zero",
                "score_note": "Cosine similarities are not probabilities",
                "provenance": {"split_sha256": digest(args.split),
                               "policy_sha256": digest(args.policy),
                               "source_zip_sha256": digest(args.source_zip),
                               "baseline_code_sha256": digest(ROOT / "resolve_ai/baselines.py")},
                "privacy_note": "Only vocabulary weights and class centroids saved; no source narratives or row-level predictions."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(artifact, stream, separators=(",", ":"), sort_keys=True)
        stream.write("\n")
    print(json.dumps({"train_n": len(rows), "vocabulary_size": len(model.idf),
                      "output_sha256": digest(args.output)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
