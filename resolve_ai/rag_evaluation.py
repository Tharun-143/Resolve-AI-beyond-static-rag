"""Evaluate reviewed recall relevance separately from source-derived smoke cases."""

from __future__ import annotations

from .rag import answer_from_recalls
from .retrieval import official_record_url, title_url_consistent

ALLOWED = {"16266", "17011", "BOTH", "NONE", "UNSURE"}


def expected_ids(answer: str) -> set[str] | None:
    if answer not in ALLOWED:
        raise ValueError("Invalid human relevance answer")
    if answer == "UNSURE":
        return None
    if answer == "BOTH":
        return {"16266", "17011"}
    if answer == "NONE":
        return set()
    return {answer}


def evaluate_reviewed_queries(records: list[dict], cases: list[dict],
                              answers: dict[str, str]) -> dict:
    if len(cases) != len(answers) or set(answers) != {case["id"] for case in cases}:
        raise ValueError("One human answer is required for every case")
    rows = []
    by_id = {str(record["RecallNumber"]): record for record in records}
    for case in cases:
        truth = expected_ids(answers[case["id"]])
        if truth is None:
            rows.append({"id": case["id"], "status": "EXCLUDED_UNSURE"})
            continue
        result = answer_from_recalls(records, case["query"], model=case.get("model"),
                                     cutoff=case.get("cutoff"))
        ranked = [citation["recall_number"] for citation in result["citations"]]
        retrieved = set(ranked)
        supported_claims = 0
        for claim in result["claims"]:
            source = by_id.get(claim["recall_number"], {})
            field = claim["source_field"]
            if field in {"Title", "Description"}:
                supported_claims += claim["text"] == (source.get(field) or "").strip()
            elif field == "Hazards.Name":
                supported_claims += claim["text"] in [hazard.get("Name", "").strip()
                                                        for hazard in source.get("Hazards", [])]
        correct_citations = sum(
            citation["official_url"] == by_id.get(citation["recall_number"], {}).get("URL")
            and official_record_url(citation["official_url"])
            and title_url_consistent(citation["notice_title"], citation["official_url"])
            for citation in result["citations"])
        rows.append({"id": case["id"], "status": "SCORED",
                     "answerable": bool(truth), "expected_ids": sorted(truth),
                     "retrieved_ids": ranked,
                     "recall_at_3": len(truth & retrieved) / len(truth) if truth else None,
                     "precision_at_returned": len(truth & retrieved) / len(retrieved) if retrieved else None,
                     "first_relevant_rank": next((i + 1 for i, rid in enumerate(ranked)
                                                  if rid in truth), None),
                     "correct_abstention": not truth and not retrieved,
                     "false_citation": not truth and bool(retrieved),
                     "claim_count": len(result["claims"]),
                     "exact_field_supported_claim_count": supported_claims,
                     "citation_count": len(result["citations"]),
                     "correct_citation_identity_count": correct_citations})
    scored = [row for row in rows if row["status"] == "SCORED"]
    positive = [row for row in scored if row["answerable"]]
    negative = [row for row in scored if not row["answerable"]]
    return {"status": "REVIEWED_QUERY_EVALUATION",
            "n_scored": len(scored), "n_unsure": len(cases) - len(scored),
            "n_answerable": len(positive), "n_unanswerable": len(negative),
            "mean_recall_at_3": (sum(row["recall_at_3"] for row in positive) / len(positive)
                                 if positive else None),
            "mean_reciprocal_rank": (sum(1 / row["first_relevant_rank"]
                                         if row["first_relevant_rank"] else 0
                                         for row in positive) / len(positive) if positive else None),
            "mean_precision_at_returned_on_answerable": (
                sum(row["precision_at_returned"] or 0 for row in positive) / len(positive)
                if positive else None),
            "unanswerable_abstention_rate": (sum(row["correct_abstention"] for row in negative)
                                            / len(negative) if negative else None),
            "false_citation_count": sum(row["false_citation"] for row in negative),
            "exact_field_claim_support_rate": (
                sum(row["exact_field_supported_claim_count"] for row in scored)
                / sum(row["claim_count"] for row in scored)
                if any(row["claim_count"] for row in scored) else None),
            "citation_identity_rate": (
                sum(row["correct_citation_identity_count"] for row in scored)
                / sum(row["citation_count"] for row in scored)
                if any(row["citation_count"] for row in scored) else None),
            "no_retrieval_baseline": {"mean_recall_at_3": 0 if positive else None,
                                      "unanswerable_abstention_rate": 1 if negative else None},
            "rows": rows,
            "limitation": "Small single-reviewer challenge set over two clear handset notices; not a general RAG quality estimate."}
