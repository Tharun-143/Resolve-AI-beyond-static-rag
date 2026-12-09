"""Propose splits after final human labels and taxonomy freeze."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from resolve_ai.splits import build_splits


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-index", required=True, type=Path)
    parser.add_argument("--annotations", required=True, type=Path)
    parser.add_argument("--taxonomy", required=True, type=Path)
    parser.add_argument("--train-end", required=True)
    parser.add_argument("--validation-end", required=True)
    parser.add_argument("--allow-reviewed-subset", action="store_true",
                        help="Explicitly split only a fully reviewed, duplicate-complete subset")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    candidates = [json.loads(line) for line in args.candidate_index.read_text(encoding="utf-8").splitlines()]
    with args.annotations.open(encoding="utf-8", newline="") as stream:
        annotations = list(csv.DictReader(stream))
    taxonomy = json.loads(args.taxonomy.read_text(encoding="utf-8"))
    result = build_splits(candidates, annotations, taxonomy, args.train_end,
                          args.validation_end, allow_reviewed_subset=args.allow_reviewed_subset)
    result["input_sha256"] = {"candidate_index": sha256(args.candidate_index),
                              "annotations": sha256(args.annotations), "taxonomy": sha256(args.taxonomy)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "partitions"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
