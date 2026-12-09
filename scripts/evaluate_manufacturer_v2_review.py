"""Guarded fresh-query scoring for the issue-gated manufacturer search."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.manufacturer_evidence_v2 import answer_from_manufacturer_programs_v2

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {"pixel_7a", "pixel_6a", "pixel_4a", "iphone_14_plus", "NONE", "UNSURE"}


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
        raise ValueError("Protocol was not frozen")
    for name, expected in protocol["input_sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError(f"Input changed: {name}")
    for name, expected in protocol["code_sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError(f"Code changed: {name}")
    queue = json.loads((ROOT / "reports/experiments/manufacturer_v2_review_queue_20261111.json")
                       .read_text(encoding="utf-8"))
    answers = json.loads(args.answers.read_text(encoding="utf-8"))
    if (answers.get("status") != "USER_REVIEWED" or not answers.get("reviewer")
            or answers.get("queue_sha256") != protocol["input_sha256"]["reports/experiments/manufacturer_v2_review_queue_20261111.json"]
            or set(answers["answers"]) != {case["id"] for case in queue["cases"]}):
        raise ValueError("Incomplete or mismatched human review")
    documents = json.loads((ROOT / "data/curated/manufacturer_programs_v3_20261111.json")
                           .read_text(encoding="utf-8"))
    by_id = {document["source_id"]: document for document in documents}
    rows = []
    for case in queue["cases"]:
        label = answers["answers"][case["id"]]
        if label not in ALLOWED:
            raise ValueError(f"Invalid answer: {case['id']}")
        if label == "UNSURE":
            rows.append({"id": case["id"], "status": "EXCLUDED_UNSURE"})
            continue
        expected = set() if label == "NONE" else {label}
        result = answer_from_manufacturer_programs_v2(documents, case["query"], model=case["model"])
        ranked = list(dict.fromkeys(citation["source_id"] for citation in result["citations"]))
        retrieved = set(ranked)
        exact_claims = sum(any(chunk["chunk_sha256"] == claim["chunk_sha256"]
                               and chunk["text"] == claim["text"]
                               and chunk["field"] == claim["source_field"]
                               for chunk in by_id[claim["source_id"]]["chunks"])
                           for claim in result["claims"])
        valid_citations = sum(citation["official_url"] == by_id[citation["source_id"]]["official_url"]
                              and citation["source_sha256"] == by_id[citation["source_id"]]["source_sha256"]
                              for citation in result["citations"])
        rows.append({"id": case["id"], "status": "SCORED", "expected_ids": sorted(expected),
                     "retrieved_ids": ranked, "answerable": bool(expected),
                     "recall_at_3": len(expected & retrieved) / len(expected) if expected else None,
                     "precision_at_returned": len(expected & retrieved) / len(retrieved) if retrieved else None,
                     "correct_abstention": not expected and not retrieved,
                     "false_citation": not expected and bool(retrieved),
                     "claim_count": len(result["claims"]), "exact_claim_count": exact_claims,
                     "citation_count": len(result["citations"]), "valid_citation_count": valid_citations})
    scored = [row for row in rows if row["status"] == "SCORED"]
    positive = [row for row in scored if row["answerable"]]
    negative = [row for row in scored if not row["answerable"]]
    claim_count = sum(row["claim_count"] for row in scored)
    citation_count = sum(row["citation_count"] for row in scored)
    report = {"status": "REVIEWED_MANUFACTURER_QUERY_EVALUATION_V2",
              "n_scored": len(scored), "n_unsure": len(rows) - len(scored),
              "n_answerable": len(positive), "n_unanswerable": len(negative),
              "mean_recall_at_3": sum(row["recall_at_3"] for row in positive) / len(positive) if positive else None,
              "mean_precision_at_returned_on_answerable": sum(row["precision_at_returned"] or 0 for row in positive)
                                                       / len(positive) if positive else None,
              "unanswerable_abstention_rate": sum(row["correct_abstention"] for row in negative)
                                               / len(negative) if negative else None,
              "false_citation_count": sum(row["false_citation"] for row in negative),
              "exact_field_claim_support_rate": sum(row["exact_claim_count"] for row in scored)
                                                / claim_count if claim_count else None,
              "citation_identity_rate": sum(row["valid_citation_count"] for row in scored)
                                        / citation_count if citation_count else None,
              "no_retrieval_baseline": {"mean_recall_at_3": 0 if positive else None,
                                        "unanswerable_abstention_rate": 1 if negative else None},
              "rows": rows,
              "provenance": {"protocol_sha256": digest(args.protocol),
                             "answers_sha256": digest(args.answers), "reviewer": answers["reviewer"]},
              "limitation": "Six selected questions over four pages; one reviewer; no broad quality estimate."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
