"""Extractive, citation-bound response over a saved official recall snapshot."""

from __future__ import annotations

from .grounding import evidence_brief
from .redaction import minimize_identifiers
from .retrieval import search_recalls


def answer_from_recalls(records: list[dict], query: str, *, model: str | None = None,
                        cutoff: str | None = None, top_k: int = 3) -> dict:
    """Return source-field facts, never an inferred recall or repair instruction."""
    if top_k < 1:
        raise ValueError("top_k must be positive")
    if not model or not model.strip():
        return {
            "status": "ABSTAIN_NO_USABLE_MODEL_IDENTIFIER",
            "answer": "I need the exact phone model to check official recall notices in this saved evidence snapshot.",
            "claims": [], "citations": [],
            "scope_note": "A general keyword match cannot establish which phone a notice covers.",
        }
    clean_query = minimize_identifiers(query)
    result = search_recalls(records, clean_query, cutoff=cutoff, top_k=top_k,
                            required_model=model, handset_only=True)
    brief = evidence_brief(records, result)
    if not brief.get("citations"):
        return {
            "status": result["status"],
            "answer": "I could not establish a matching official smartphone recall in this saved evidence snapshot.",
            "claims": [], "citations": [],
            "scope_note": "This is not proof that no recall exists or that the product is safe.",
        }
    claims = []
    for citation in brief["citations"]:
        rid = citation["recall_number"]
        claims.append({"text": citation["notice_title"],
                       "source_field": "Title", "recall_number": rid})
        if citation["description_excerpt"]:
            claims.append({"text": citation["description_excerpt"],
                           "source_field": "Description", "recall_number": rid})
        for excerpt in citation["hazard_excerpts"]:
            claims.append({"text": excerpt, "source_field": "Hazards.Name",
                           "recall_number": rid})
    return {
        "status": "OFFICIAL_NOTICE_CANDIDATES_REQUIRE_PRODUCT_REVIEW",
        "answer": (f"I found {len(brief['citations'])} official smartphone recall notice "
                   f"candidate(s) in this saved snapshot. Review the cited notices and the "
                   "exact model, sale period, and serial details before deciding applicability."),
        "claims": claims,
        "citations": brief["citations"],
        "scope_note": "Notice fields are quoted from the saved official records. Product applicability remains unverified.",
    }
