"""Freeze the narrow RAG evaluation before human relevance labels arrive."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CODE = ("resolve_ai/retrieval.py", "resolve_ai/grounding.py", "resolve_ai/rag.py",
        "resolve_ai/rag_evaluation.py")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    queue = json.loads(args.queue.read_text(encoding="utf-8"))
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if sha256(args.source) != manifest["sha256"] or queue["source_snapshot_sha256"] != manifest["sha256"]:
        raise ValueError("Query queue and official source do not match")
    if queue["status"] != "AWAITING_INDEPENDENT_HUMAN_RELEVANCE_REVIEW":
        raise ValueError("Expected unreviewed held-out query queue")
    frozen = {"status": "FROZEN_BEFORE_HUMAN_REVIEW",
              "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
              "source_sha256": sha256(args.source), "queue_sha256": sha256(args.queue),
              "code_sha256": {name: sha256(ROOT / name) for name in CODE},
              "metrics": ["mean_recall_at_3", "mean_reciprocal_rank",
                          "mean_precision_at_returned_on_answerable",
                          "unanswerable_abstention_rate", "false_citation_count",
                          "exact_field_claim_support_rate", "citation_identity_rate"],
              "comparison": "No retrieval always abstains; lexical retrieval uses the frozen local code",
              "limitation": "Two related Galaxy Note7 notices; one reviewer; selected query challenge set. No population or broad RAG claim."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(frozen, stream, indent=2)
        stream.write("\n")
    print(json.dumps(frozen, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
