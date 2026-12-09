"""Measure the frozen classifier's inference time and fixed abstention policy."""

import argparse
import hashlib
import json
import platform
import statistics
from pathlib import Path
from time import perf_counter

from resolve_ai.baselines import TfidfCentroidBaseline, macro_f1
from resolve_ai.experiments import load_incident_texts, validate_split


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int((len(ordered) - 1) * fraction))]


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
    if (split.get("status") != "FROZEN" or policy.get("status") != "FROZEN_BEFORE_TEST"
            or policy.get("selected_model") != "tfidf_centroid"
            or policy.get("split_sha256") != digest(args.split)
            or policy.get("abstention_policy") != "tfidf_centroid abstains only when both cosine scores are zero"
            or manifest.get("sha256") != digest(args.source_zip)):
        raise ValueError("Frozen split, model policy, or official source hash mismatch")
    labels = ["smartphone", "not_smartphone"]
    validate_split(split, labels, final=True)
    partitions = split["partitions"]
    ids = {row["source_record_id"] for rows in partitions.values() for row in rows}
    texts = load_incident_texts(args.source_zip, ids)
    train = partitions["train"]
    model = TfidfCentroidBaseline().fit(
        [texts[row["source_record_id"]] for row in train],
        [row["eligibility_label"] for row in train])
    report = {"status": "FROZEN_SELECTED_MODEL_DESCRIPTIVE_MEASUREMENT",
              "selected_model": "tfidf_centroid",
              "policy": "Abstain only when both cosine scores are zero; no threshold tuning",
              "runtime": {"python": platform.python_version(), "platform": platform.platform()},
              "partitions": {},
              "provenance": {"split_sha256": digest(args.split),
                             "policy_sha256": digest(args.policy),
                             "source_zip_sha256": digest(args.source_zip)},
              "limitation": "Local warm-process timing on a small selected challenge set; not a service-level latency guarantee."}
    for name in ("validation", "test"):
        rows = partitions[name]
        examples = [texts[row["source_record_id"]] for row in rows]
        truth = [row["eligibility_label"] for row in rows]
        predictions = model.predict(examples)
        metrics = macro_f1(truth, predictions, labels)
        # Warm the process, then time fixed single-record inference without reading files.
        for _ in range(3):
            model.predict(examples)
        times_ms = []
        for _ in range(30):
            for example in examples:
                start = perf_counter()
                model.predict_one(example)
                times_ms.append((perf_counter() - start) * 1000)
        abstained = sum(value is None for value in predictions)
        report["partitions"][name] = {
            "n": len(rows), "abstained": abstained,
            "coverage": metrics["coverage"],
            "accuracy_on_covered": (sum(y == p for y, p in zip(truth, predictions) if p is not None)
                                    / (len(rows) - abstained) if abstained < len(rows) else None),
            "macro_f1_with_abstentions_as_errors": metrics["macro_f1"],
            "single_record_warm_ms": {"median": statistics.median(times_ms),
                                      "p95": percentile(times_ms, 0.95),
                                      "n_measurements": len(times_ms)},
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report["partitions"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
