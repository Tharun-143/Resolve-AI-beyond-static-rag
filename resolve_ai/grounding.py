"""Conservative evidence brief built from exact official recall fields."""

from __future__ import annotations

from .retrieval import official_record_url, title_url_consistent


def evidence_brief(records: list[dict], retrieval: dict, *, max_hazard_chars: int = 240) -> dict:
    if not retrieval.get("evidence"):
        return {"status": "ABSTAIN_NO_CITED_EVIDENCE", "summary": None, "citations": [],
                "note": "No claim about recall absence or product safety follows from this saved subset."}
    by_key = {(str(r.get("RecallNumber")), r.get("URL")): r for r in records}
    citations = []
    for hit in retrieval["evidence"]:
        key = (str(hit.get("recall_number")), hit.get("official_url"))
        record = by_key.get(key)
        if not record:
            continue
        title = record.get("Title") or ""
        url = record.get("URL") or ""
        if not official_record_url(url) or not title_url_consistent(title, url) or title != hit.get("title"):
            continue
        hazards = [h.get("Name", "").strip()[:max_hazard_chars]
                   for h in record.get("Hazards") or [] if h.get("Name", "").strip()]
        description = (record.get("Description") or "").strip()
        citations.append({"recall_number": key[0], "official_url": url,
                          "notice_title": title, "description_excerpt": description,
                          "hazard_excerpts": hazards[:2],
                          "source_fields": ["Title"] + (["Description"] if description else [])
                          + (["Hazards.Name"] if hazards else []),
                          "field_support": "EXACT_SOURCE_FIELD",
                          "product_applicability": "UNVERIFIED"})
    if not citations:
        return {"status": "ABSTAIN_SOURCE_MISMATCH", "summary": None, "citations": []}
    return {"status": "CITED_NOTICE_CANDIDATES_REQUIRE_REVIEW",
            "summary": f"{len(citations)} official recall notice candidate(s) in the saved snapshot require product-match review.",
            "citations": citations,
            "note": "These are source-field excerpts, not a finding that any notice applies to the queried phone. No repair advice is generated."}
