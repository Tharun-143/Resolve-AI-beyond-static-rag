"""Post-evaluation conservative facet check for exact-field recall answers.

This version was developed after inspecting the 12 reviewed RAG queries. Those
queries are regression cases for v2, not an independent v2 test set.
"""

from __future__ import annotations

import re

from .rag import answer_from_recalls


DETAIL_PATTERNS = {
    "charging": re.compile(r"\b(?:during|while)\s+charging\b", re.I),
    "replacement": re.compile(r"\breplacement\b", re.I),
    "green_battery_icon": re.compile(r"\bgreen\s+battery\s+icon\b", re.I),
}
SOURCE_PATTERNS = {
    "charging": re.compile(r"\bcharg(?:e|ed|es|ing)\b", re.I),
    "replacement": re.compile(r"\breplacement\b", re.I),
    "green_battery_icon": re.compile(r"\bgreen\s+battery\s+icon\b", re.I),
}


def answer_from_recalls_v2(records: list[dict], query: str, *, model: str | None = None,
                           cutoff: str | None = None, top_k: int = 3) -> dict:
    base = answer_from_recalls(records, query, model=model, cutoff=cutoff, top_k=top_k)
    if not base["citations"]:
        return base
    required = [name for name, pattern in DETAIL_PATTERNS.items() if pattern.search(query)]
    if not required:
        return base
    selected = []
    for citation in base["citations"]:
        source_text = " ".join([citation["notice_title"],
                                citation["description_excerpt"],
                                *citation["hazard_excerpts"]])
        if all(SOURCE_PATTERNS[name].search(source_text) for name in required):
            selected.append(citation)
    if not selected:
        return {"status": "ABSTAIN_UNSUPPORTED_QUESTION_DETAIL",
                "answer": "The saved official notices do not explicitly support that question detail.",
                "claims": [], "citations": [],
                "scope_note": "This is not proof that no recall exists or that the product is safe."}
    kept = {citation["recall_number"] for citation in selected}
    return {**base, "citations": selected,
            "claims": [claim for claim in base["claims"] if claim["recall_number"] in kept],
            "answer": (f"I found {len(selected)} official notice candidate(s) with the stated "
                       "detail in a saved source field. Confirm exact product applicability in the notices."),
            "status": "OFFICIAL_NOTICE_CANDIDATES_REQUIRE_PRODUCT_REVIEW"}
