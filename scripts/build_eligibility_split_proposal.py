"""Propose a hash-bound chronological eligibility split from final reviewed labels."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

from resolve_ai.splits import build_eligibility_splits


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-index", required=True, type=Path)
    parser.add_argument("--annotations", required=True, type=Path)
    parser.add_argument("--train-end", required=True)
    parser.add_argument("--validation-end", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    candidates = [json.loads(line) for line in args.candidate_index.read_text(encoding="utf-8").splitlines()]
    with args.annotations.open(encoding="utf-8", newline="") as stream:
        annotations = list(csv.DictReader(stream))
    result = build_eligibility_splits(candidates, annotations, args.train_end, args.validation_end)
    result["input_sha256"] = {"candidate_index": sha256(args.candidate_index),
                              "annotations": sha256(args.annotations)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in result.items() if key != "partitions"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
