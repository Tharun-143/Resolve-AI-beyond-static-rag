"""Strict model-gated, source-field retrieval for manufacturer service pages."""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import date

from .redaction import minimize_identifiers

TOKEN = re.compile(r"[a-z0-9]+")
STOP = {"a", "an", "the", "is", "are", "there", "my", "i", "for", "with", "does",
        "do", "have", "has", "in", "on", "of", "to", "and", "or", "this", "that",
        "program", "programme", "service", "phone", "device"}
ALIASES = {
    "pixel 7a": "pixel_7a", "google pixel 7a": "pixel_7a",
    "pixel 6a": "pixel_6a", "google pixel 6a": "pixel_6a",
    "pixel 4a": "pixel_4a", "google pixel 4a": "pixel_4a",
    "iphone 14 plus": "iphone_14_plus", "apple iphone 14 plus": "iphone_14_plus",
}


def terms(text: str) -> list[str]:
    replace = {"swelling": "swell", "swollen": "swell", "swelled": "swell",
               "overheating": "overheat", "overheated": "overheat",
               "charging": "charge", "charged": "charge",
               "camera": "camera", "cameras": "camera"}
    return [replace.get(word, word) for word in TOKEN.findall(text.casefold())]


def search_manufacturer_programs(documents: list[dict], query: str, *, model: str | None,
                                 cutoff: str | None = None, top_k: int = 3) -> dict:
    if top_k < 1:
        raise ValueError("top_k must be positive")
    key = " ".join((model or "").casefold().split())
    source_id = ALIASES.get(key)
    if not source_id:
        return {"status": "ABSTAIN_NO_SUPPORTED_EXACT_MODEL", "evidence": []}
    matches = [document for document in documents if document["source_id"] == source_id]
    if len(matches) != 1:
        raise ValueError("Expected one document for each supported model")
    document = matches[0]
    if cutoff:
        requested = date.fromisoformat(cutoff)
        snapshot = date.fromisoformat(document["retrieved_at_utc"][:10])
        if requested < snapshot:
            return {"status": "ABSTAIN_NO_HISTORICAL_PAGE_VERSION", "evidence": []}
    query_terms = [term for term in terms(minimize_identifiers(query))
                   if term not in STOP and term not in terms(key)]
    if not query_terms:
        return {"status": "ABSTAIN_NO_ISSUE_DETAIL", "evidence": []}
    chunks = document["chunks"]
    vectors = [Counter(terms(chunk["text"])) for chunk in chunks]
    df = Counter()
    for vector in vectors:
        df.update(vector.keys())
    n = len(chunks)
    scored = []
    for i, (chunk, vector) in enumerate(zip(chunks, vectors)):
        score = sum((1 + math.log((1 + n) / (1 + df[term]))) * vector[term]
                    for term in set(query_terms) if vector[term])
        if score > 0:
            scored.append((score, i, chunk))
    scored.sort(key=lambda item: (-item[0], item[1]))
    evidence = [{"source_id": source_id, "publisher": document["publisher"],
                 "source_type": document["source_type"],
                 "official_url": document["official_url"],
                 "source_sha256": document["source_sha256"],
                 "chunk_sha256": chunk["chunk_sha256"],
                 "source_field": chunk["field"], "exact_excerpt": chunk["text"],
                 "retrieved_at_utc": document["retrieved_at_utc"],
                 "device_eligibility": "UNVERIFIED"}
                for _, _, chunk in scored[:top_k]]
    return {"status": "MANUFACTURER_PROGRAM_CANDIDATES_REQUIRE_ELIGIBILITY_CHECK"
            if evidence else "ABSTAIN_NO_RELEVANT_SOURCE_FIELD",
            "evidence": evidence,
            "note": "A service program is not a CPSC recall; page relevance does not establish individual device eligibility."}


def answer_from_manufacturer_programs(documents: list[dict], query: str, *, model: str | None,
                                      cutoff: str | None = None, top_k: int = 3) -> dict:
    result = search_manufacturer_programs(documents, query, model=model, cutoff=cutoff,
                                          top_k=top_k)
    if not result["evidence"]:
        return {"status": result["status"], "answer": "No supported manufacturer program answer from this saved evidence set.",
                "claims": [], "citations": [],
                "scope_note": "This does not prove that no program exists or that a device is eligible."}
    return {"status": result["status"],
            "answer": ("I found an official manufacturer service-program page with matching source text. "
                       "Check the linked page for current terms and device-specific eligibility."),
            "claims": [{"text": hit["exact_excerpt"], "source_field": hit["source_field"],
                        "source_id": hit["source_id"], "chunk_sha256": hit["chunk_sha256"]}
                       for hit in result["evidence"]],
            "citations": result["evidence"],
            "scope_note": "Manufacturer service program, not a CPSC recall; device eligibility is unverified."}
