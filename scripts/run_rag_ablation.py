"""Compare frozen recall v1 and v2 on the second reviewed query set."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.rag_evaluation import evaluate_reviewed_queries


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recalls", required=True, type=Path)
    parser.add_argument("--queue", required=True, type=Path)
    parser.add_argument("--answers", required=True, type=Path)
    parser.add_argument("--v2-report", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    queue = json.loads(args.queue.read_text(encoding="utf-8"))
    answers = json.loads(args.answers.read_text(encoding="utf-8"))
    v2 = json.loads(args.v2_report.read_text(encoding="utf-8"))
    if answers["queue_sha256"] != digest(args.queue):
        raise ValueError("Review queue hash mismatch")
    cases = [case for case in queue["cases"] if case["lane"] == "recall"]
    labels = {case["id"]: answers["answers"][case["id"]] for case in cases}
    v1 = evaluate_reviewed_queries(json.loads(args.recalls.read_text(encoding="utf-8")), cases, labels)
    fields = ("n_scored", "n_answerable", "n_unanswerable", "mean_recall_at_3",
              "mean_precision_at_returned_on_answerable", "unanswerable_abstention_rate",
              "false_citation_count", "exact_field_claim_support_rate", "citation_identity_rate")
    report = {"status": "RECALL_DETAIL_FILTER_ABLATION",
              "v1_without_detail_filter": {key: v1[key] for key in fields},
              "v2_with_detail_filter": {key: v2["summaries"]["recall"][key] for key in fields},
              "provenance": {"source_sha256": digest(args.recalls),
                             "queue_sha256": digest(args.queue),
                             "answers_sha256": digest(args.answers),
                             "v2_report_sha256": digest(args.v2_report)},
              "limitation": "Five selected single-reviewer questions. C01 has overlapping notice coverage; not a population effect estimate."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
