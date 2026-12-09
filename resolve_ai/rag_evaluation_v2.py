"""Independent query scoring for recall v2 and manufacturer program lanes."""

from __future__ import annotations

from .manufacturer_evidence import answer_from_manufacturer_programs
from .rag_v2 import answer_from_recalls_v2
from .retrieval import official_record_url, title_url_consistent


def evaluate(records: list[dict], documents: list[dict], cases: list[dict],
             answers: dict[str, str]) -> dict:
    if len(cases) != len(answers) or set(answers) != {case["id"] for case in cases}:
        raise ValueError("One review answer is required for every case")
    recall_by_id = {str(record["RecallNumber"]): record for record in records}
    document_by_id = {document["source_id"]: document for document in documents}
    rows = []
    for case in cases:
        label = answers[case["id"]]
        allowed = ({"16266", "17011", "BOTH", "NONE", "UNSURE"}
                   if case["lane"] == "recall" else
                   {"pixel_7a", "pixel_6a", "pixel_4a", "iphone_14_plus", "NONE", "UNSURE"})
        if label not in allowed:
            raise ValueError(f"Invalid review answer for {case['id']}")
        if label == "UNSURE":
            rows.append({"id": case["id"], "lane": case["lane"], "status": "EXCLUDED_UNSURE"})
            continue
        truth = ({"16266", "17011"} if label == "BOTH" else
                 set() if label == "NONE" else {label})
        if case["lane"] == "recall":
            result = answer_from_recalls_v2(records, case["query"], model=case.get("model"))
            ranked = [citation["recall_number"] for citation in result["citations"]]
            exact_claims = 0
            for claim in result["claims"]:
                record = recall_by_id.get(claim["recall_number"], {})
                field = claim["source_field"]
                if field in {"Title", "Description"}:
                    exact_claims += claim["text"] == (record.get(field) or "").strip()
                elif field == "Hazards.Name":
                    exact_claims += claim["text"] in [hazard.get("Name", "").strip()
                                                        for hazard in record.get("Hazards", [])]
            valid_citations = sum(
                citation["official_url"] == recall_by_id.get(citation["recall_number"], {}).get("URL")
                and official_record_url(citation["official_url"])
                and title_url_consistent(citation["notice_title"], citation["official_url"])
                for citation in result["citations"])
        elif case["lane"] == "manufacturer":
            result = answer_from_manufacturer_programs(documents, case["query"], model=case.get("model"))
            ranked = list(dict.fromkeys(citation["source_id"] for citation in result["citations"]))
            exact_claims = sum(
                any(chunk["chunk_sha256"] == claim["chunk_sha256"]
                    and chunk["text"] == claim["text"]
                    and chunk["field"] == claim["source_field"]
                    for chunk in document_by_id.get(claim["source_id"], {}).get("chunks", []))
                for claim in result["claims"])
            valid_citations = sum(
                citation["official_url"] == document_by_id.get(citation["source_id"], {}).get("official_url")
                and citation["source_sha256"] == document_by_id.get(citation["source_id"], {}).get("source_sha256")
                for citation in result["citations"])
        else:
            raise ValueError("Unknown evidence lane")
        retrieved = set(ranked)
        rows.append({"id": case["id"], "lane": case["lane"], "status": "SCORED",
                     "expected_ids": sorted(truth), "retrieved_ids": ranked,
                     "answerable": bool(truth),
                     "recall_at_3": len(truth & retrieved) / len(truth) if truth else None,
                     "precision_at_returned": len(truth & retrieved) / len(retrieved) if retrieved else None,
                     "first_relevant_rank": next((i + 1 for i, value in enumerate(ranked)
                                                  if value in truth), None),
                     "correct_abstention": not truth and not retrieved,
                     "false_citation": not truth and bool(retrieved),
                     "claim_count": len(result["claims"]),
                     "exact_field_supported_claim_count": exact_claims,
                     "citation_count": len(result["citations"]),
                     "correct_citation_identity_count": valid_citations})
    summaries = {}
    for lane in ("recall", "manufacturer"):
        scored = [row for row in rows if row["lane"] == lane and row["status"] == "SCORED"]
        positive = [row for row in scored if row["answerable"]]
        negative = [row for row in scored if not row["answerable"]]
        claim_count = sum(row["claim_count"] for row in scored)
        citation_count = sum(row["citation_count"] for row in scored)
        summaries[lane] = {
            "n_scored": len(scored), "n_answerable": len(positive), "n_unanswerable": len(negative),
            "mean_recall_at_3": sum(row["recall_at_3"] for row in positive) / len(positive) if positive else None,
            "mean_reciprocal_rank": sum(1 / row["first_relevant_rank"] if row["first_relevant_rank"] else 0
                                        for row in positive) / len(positive) if positive else None,
            "mean_precision_at_returned_on_answerable": sum(row["precision_at_returned"] or 0
                                                               for row in positive) / len(positive) if positive else None,
            "unanswerable_abstention_rate": sum(row["correct_abstention"] for row in negative) / len(negative)
                                             if negative else None,
            "false_citation_count": sum(row["false_citation"] for row in negative),
            "exact_field_claim_support_rate": sum(row["exact_field_supported_claim_count"] for row in scored)
                                              / claim_count if claim_count else None,
            "citation_identity_rate": sum(row["correct_citation_identity_count"] for row in scored)
                                      / citation_count if citation_count else None,
            "no_retrieval_baseline": {"mean_recall_at_3": 0 if positive else None,
                                      "unanswerable_abstention_rate": 1 if negative else None},
        }
    return {"status": "REVIEWED_QUERY_EVALUATION_V2", "summaries": summaries, "rows": rows,
            "limitation": "Small single-reviewer challenge set over two related recalls and four manufacturer pages; no broad quality claim."}
