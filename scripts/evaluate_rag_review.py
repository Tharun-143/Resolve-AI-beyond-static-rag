"""Run the guarded human-reviewed RAG query evaluation."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.rag_evaluation import evaluate_reviewed_queries

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recalls", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--queue", required=True, type=Path)
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--answers", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    queue = json.loads(args.queue.read_text(encoding="utf-8"))
    protocol = json.loads(args.protocol.read_text(encoding="utf-8"))
    answers = json.loads(args.answers.read_text(encoding="utf-8"))
    if sha256(args.recalls) != manifest["sha256"] or queue["source_snapshot_sha256"] != manifest["sha256"]:
        raise ValueError("RAG source snapshot hash mismatch")
    if (protocol.get("status") != "FROZEN_BEFORE_HUMAN_REVIEW"
            or protocol.get("source_sha256") != manifest["sha256"]
            or protocol.get("queue_sha256") != sha256(args.queue)):
        raise ValueError("Frozen RAG evaluation protocol does not match inputs")
    for name, digest in protocol["code_sha256"].items():
        if sha256(ROOT / name) != digest:
            raise ValueError(f"RAG code changed after protocol freeze: {name}")
    if answers.get("status") != "USER_REVIEWED" or not answers.get("reviewer"):
        raise ValueError("Human review is required before scoring")
    if answers.get("queue_sha256") != sha256(args.queue):
        raise ValueError("Answers do not match the frozen query queue")
    report = evaluate_reviewed_queries(
        json.loads(args.recalls.read_text(encoding="utf-8")),
        queue["cases"], answers["answers"])
    report["provenance"] = {"source_sha256": manifest["sha256"],
                            "queue_sha256": sha256(args.queue),
                            "protocol_sha256": sha256(args.protocol),
                            "answers_sha256": sha256(args.answers),
                            "reviewer": answers["reviewer"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
