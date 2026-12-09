"""Controlled retrieval outage and validated lexical fallback demonstration."""

from __future__ import annotations

from time import perf_counter

from .recovery import RecoveryController, State
from .retrieval import official_record_url, search_recalls


def run_retrieval_fault(records: list[dict], query: str, *, fallback_valid: bool,
                        active_version: str = "primary-index-unavailable",
                        fallback_version: str = "official-lexical-snapshot") -> dict:
    """Inject a logical index outage; no files or live services are modified."""
    started = perf_counter()
    controller = RecoveryController(active_version=active_version)
    controller.warn("CONTROLLED_RETRIEVAL_INDEX_UNAVAILABLE")
    controller.degrade("PRIMARY_INDEX_QUERY_BLOCKED")
    controller.try_fallback(fallback_version, lambda _: fallback_valid and isinstance(records, list))
    retrieval = None
    if controller.state == State.MONITORING:
        retrieval = search_recalls(records, query, handset_only=True)
        safe_response = retrieval["status"].startswith("ABSTAIN_") or all(
            official_record_url(item["official_url"]) for item in retrieval["evidence"])
    else:
        safe_response = False
    elapsed_ms = round((perf_counter() - started) * 1000, 3)
    return {"status": "SAFE_FALLBACK_RESPONSE" if safe_response else "NEEDS_HUMAN_REVIEW",
            "fault": "CONTROLLED_RETRIEVAL_INDEX_UNAVAILABLE",
            "restoration_criterion": "Local fallback returns official cited candidates or an explicit abstention",
            "criterion_met": safe_response, "final_state": controller.state.value,
            "active_version": controller.active_version, "retrieval_status": retrieval["status"] if retrieval else None,
            "candidate_count": len(retrieval["evidence"]) if retrieval else 0,
            "elapsed_ms_local": elapsed_ms, "events": controller.events,
            "interpretation": "Controlled local component test, not production availability or retrieval-quality evidence."}
