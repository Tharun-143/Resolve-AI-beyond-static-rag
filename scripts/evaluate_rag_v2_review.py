"""Score a frozen independent review set for recall v2 and manufacturer pages."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.rag_evaluation_v2 import evaluate

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--answers", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text(encoding="utf-8"))
    if protocol.get("status") != "FROZEN_BEFORE_HUMAN_REVIEW":
        raise ValueError("Evaluation protocol is not frozen")
    for name, expected in protocol["input_sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError(f"Input changed after freeze: {name}")
    for name, expected in protocol["code_sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError(f"Code changed after freeze: {name}")
    answers = json.loads(args.answers.read_text(encoding="utf-8"))
    if answers.get("status") != "USER_REVIEWED" or not answers.get("reviewer"):
        raise ValueError("Human review is required")
    if answers.get("queue_sha256") != protocol["input_sha256"]["reports/experiments/rag_v2_review_queue_20261111.json"]:
        raise ValueError("Answers are for a different query set")
    queue = json.loads((ROOT / "reports/experiments/rag_v2_review_queue_20261111.json").read_text(encoding="utf-8"))
    records = json.loads((ROOT / "data/raw/cpsc_recalls/20261026T174241Z/recalls.json").read_text(encoding="utf-8"))
    documents = json.loads((ROOT / "data/curated/manufacturer_programs_v3_20261111.json").read_text(encoding="utf-8"))
    report = evaluate(records, documents, queue["cases"], answers["answers"])
    report["provenance"] = {"protocol_sha256": digest(args.protocol),
                            "answers_sha256": digest(args.answers),
                            "reviewer": answers["reviewer"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report["summaries"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
