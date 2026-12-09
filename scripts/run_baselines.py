"""Run guarded local classification baselines on a reviewed CPSC split."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.experiments import evaluate_baselines, load_incident_texts, validate_split


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", type=Path, required=True)
    parser.add_argument("--candidate-index", type=Path, required=True)
    parser.add_argument("--candidate-manifest", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--taxonomy", type=Path,
                        help="Required only for hazard-target splits")
    parser.add_argument("--source-zip", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--final-test", action="store_true")
    args = parser.parse_args()
    split = json.loads(args.split.read_text(encoding="utf-8"))
    inputs = split.get("input_sha256", {})
    for key, path in (("candidate_index", args.candidate_index),
                      ("annotations", args.annotations)):
        if sha256(path) != inputs.get(key):
            raise ValueError(f"{key} hash does not match the split manifest")
    if split.get("target") == "smartphone_handset_eligibility":
        if args.taxonomy is not None:
            raise ValueError("Eligibility split does not use a hazard taxonomy")
        labels = ["smartphone", "not_smartphone"]
    else:
        if args.taxonomy is None or sha256(args.taxonomy) != inputs.get("taxonomy"):
            raise ValueError("Hazard taxonomy hash does not match the split manifest")
        taxonomy = json.loads(args.taxonomy.read_text(encoding="utf-8"))
        if taxonomy.get("status") != "FROZEN":
            raise ValueError("A frozen taxonomy is required")
        labels = taxonomy["labels"]
    candidate_manifest = json.loads(args.candidate_manifest.read_text(encoding="utf-8"))
    if candidate_manifest["candidate_index_sha256"] != inputs["candidate_index"]:
        raise ValueError("Candidate index does not match its manifest")
    source_manifest = json.loads(args.source_manifest.read_text(encoding="utf-8"))
    if sha256(args.source_zip) != source_manifest["sha256"]:
        raise ValueError("Source ZIP hash does not match its manifest")
    if source_manifest["sha256"] != candidate_manifest["source_sha256"]:
        raise ValueError("Source ZIP does not match the candidate snapshot")
    validate_split(split, labels, final=args.final_test)
    target = "test" if args.final_test else "validation"
    ids = {row["source_record_id"] for name in ("train", target) for row in split["partitions"][name]}
    texts = load_incident_texts(args.source_zip, ids)
    result = evaluate_baselines(split, labels, texts, final=args.final_test)
    result["provenance"] = {"split_sha256": sha256(args.split),
                            "source_zip_sha256": source_manifest["sha256"]}
    if args.taxonomy is not None:
        result["provenance"]["taxonomy_sha256"] = sha256(args.taxonomy)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
