"""Evidence-only lexical recall retrieval. No generated safety advice."""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime
from urllib.parse import unquote, urlparse

TOKEN = re.compile(r"[a-z0-9]+")
OFFICIAL_RECALL_HOSTS = {"cpsc.gov", "www.cpsc.gov", "saferproducts.gov", "www.saferproducts.gov"}
SLUG_STOPWORDS = {"recall", "recalls", "due", "to", "of", "for", "and", "the", "a", "an", "by", "on", "in", "cpsc", "announces", "announce"}
HANDSET_TITLE = re.compile(r"\b(?:smartphones?|iphone|pixel\s*\d|galaxy\s*note\s*7|galaxy\s*(?:s|a|z)\s*\d)\b", re.I)
NON_HANDSET_TITLE = re.compile(r"\b(?:toy|toys|case|cases|charger|chargers|battery|batteries|earphone|earphones|headphone|headphones|camera\s*grip|cordless|conference|telephone)\b", re.I)


def tokens(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


def official_record_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and parsed.hostname in OFFICIAL_RECALL_HOSTS


def title_url_consistent(title: str, url: str) -> bool:
    """A conservative local sanity check, not a claim-support verification."""
    title_terms = {t for t in tokens(title) if len(t) >= 4 and t not in SLUG_STOPWORDS}
    path_terms = {t for t in tokens(unquote(urlparse(url).path)) if len(t) >= 4 and t not in SLUG_STOPWORDS}
    return len(title_terms & path_terms) >= 2


def date_prefix(value: str) -> str | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value[:10]).date().isoformat()
    except ValueError:
        return None


def recall_text(record: dict) -> str:
    parts = [record.get("Title") or "", record.get("Description") or ""]
    for product in record.get("Products") or []:
        parts.extend([product.get("Name") or "", product.get("Description") or "", product.get("Model") or ""])
    for hazard in record.get("Hazards") or []:
        parts.append(hazard.get("Name") or "")
    return " ".join(parts)


def handset_notice_candidate(record: dict) -> bool:
    """Conservative title screen for smartphone notices, not product applicability."""
    title = record.get("Title") or ""
    return bool(HANDSET_TITLE.search(title)) and not bool(NON_HANDSET_TITLE.search(title))


def search_recalls(records: list[dict], query: str, *, cutoff: str | None = None,
                   top_k: int = 5, required_model: str | None = None,
                   handset_only: bool = False) -> dict:
    """Rank official recall candidates; historical cutoff uses last publication date conservatively."""
    q = tokens(query)
    if not q:
        return {"status": "ABSTAIN_EMPTY_QUERY", "evidence": []}
    if cutoff:
        datetime.fromisoformat(cutoff)
    normalized_model = " ".join((required_model or "").lower().split())
    if required_model is not None and (not normalized_model or "[" in normalized_model):
        return {"status": "ABSTAIN_NO_USABLE_MODEL_IDENTIFIER", "evidence": []}
    docs = []
    for record in records:
        if handset_only and not handset_notice_candidate(record):
            continue
        url = record.get("URL") or ""
        published = date_prefix(record.get("LastPublishDate") or "")
        if (not official_record_url(url) or not title_url_consistent(record.get("Title") or "", url)
                or not record.get("RecallNumber") or not published):
            continue
        if cutoff and published > cutoff:
            continue
        evidence_text = recall_text(record)
        if required_model is not None:
            model_pattern = r"(?<![a-z0-9])" + re.escape(normalized_model).replace(r"\ ", r"\s+") + r"(?![a-z0-9])"
            if not re.search(model_pattern, evidence_text.lower()):
                continue
        terms = tokens(evidence_text)
        if terms:
            docs.append((record, terms, published))
    if not docs:
        return {"status": "ABSTAIN_NO_EXACT_PRODUCT_MATCH" if required_model is not None else "ABSTAIN_NO_ELIGIBLE_EVIDENCE", "evidence": []}
    n = len(docs)
    avg_len = sum(len(t) for _, t, _ in docs) / n
    df = Counter()
    for _, terms, _ in docs:
        df.update(set(terms))
    scored = []
    for record, terms, published in docs:
        freq = Counter(terms)
        score = 0.0
        for term in set(q):
            if not freq[term]:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            score += idf * freq[term] * 2.2 / (freq[term] + 1.2 * (0.25 + 0.75 * len(terms) / avg_len))
        if score > 0:
            scored.append((score, record, published))
    scored.sort(key=lambda x: (-x[0], str(x[1].get("RecallNumber"))))
    evidence = [{
        "recall_number": record["RecallNumber"],
        "title": record.get("Title"),
        "official_url": record["URL"],
        "recall_date": date_prefix(record.get("RecallDate") or ""),
        "last_publish_date": published,
        "retrieval_score": round(score, 4),
        "product_match": "UNVERIFIED",
        "evidence_type": "OFFICIAL_RECALL_NOTICE",
    } for score, record, published in scored[:top_k]]
    return {"status": "CANDIDATES_REQUIRE_PRODUCT_MATCH_REVIEW" if evidence else "ABSTAIN_NO_LEXICAL_MATCH",
            "evidence": evidence,
            "note": "A lexical match does not establish that a recall applies to the queried product or model."}
