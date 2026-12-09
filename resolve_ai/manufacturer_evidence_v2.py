"""Issue-gated manufacturer service evidence, developed after the first review."""

from __future__ import annotations

import re

from .manufacturer_evidence import ALIASES, answer_from_manufacturer_programs


ISSUE_PATTERNS = {
    "battery_swelling": re.compile(r"\b(?:swell(?:ing|en)?|swollen|bulg(?:e|ing)|puff(?:ed|ing)?)\b", re.I),
    "battery_overheating": re.compile(r"\b(?:overheat(?:ing|ed)?|hot|heat(?:ing)?)\b", re.I),
    "battery_performance": re.compile(r"\b(?:battery\s+(?:performance|capacity|life|update|management)|battery\s+replacement)\b", re.I),
    "rear_camera": re.compile(r"\b(?:rear\s+camera|camera\s+(?:preview|repair|issue)|no\s+preview)\b", re.I),
    "screen_damage": re.compile(r"\b(?:crack(?:ed)?\s+screen|screen\s+(?:crack|damage|repair))\b", re.I),
}
SUPPORTED = {
    "pixel_7a": {"battery_swelling"},
    "pixel_6a": {"battery_overheating", "battery_performance"},
    "pixel_4a": {"battery_performance"},
    "iphone_14_plus": {"rear_camera"},
}


def answer_from_manufacturer_programs_v2(documents: list[dict], query: str, *,
                                         model: str | None, cutoff: str | None = None,
                                         top_k: int = 3) -> dict:
    """Require an exact model and a supported issue before quoting a program page."""
    key = " ".join((model or "").casefold().split())
    source_id = ALIASES.get(key)
    if not source_id:
        return answer_from_manufacturer_programs(documents, query, model=model,
                                                 cutoff=cutoff, top_k=top_k)
    issues = {name for name, pattern in ISSUE_PATTERNS.items() if pattern.search(query)}
    if not issues or not issues <= SUPPORTED[source_id]:
        return {"status": "ABSTAIN_UNSUPPORTED_PROGRAM_ISSUE",
                "answer": "This saved manufacturer page does not directly support that issue for the exact model.",
                "claims": [], "citations": [],
                "scope_note": "This does not prove that no other program exists. Device eligibility is unverified."}
    return answer_from_manufacturer_programs(documents, query, model=model,
                                             cutoff=cutoff, top_k=top_k)
