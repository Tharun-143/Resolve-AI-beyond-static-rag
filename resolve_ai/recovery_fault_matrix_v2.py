"""Controlled fallback comparison across four logical retrieval faults."""

from __future__ import annotations

import copy
import hashlib
import json
from time import perf_counter

from .recovery import RecoveryController, State
from .recovery_experiment import _quality


def run_fault_matrix(source_bytes: bytes, expected_sha256: str,
                     cases: list[dict], answers: dict[str, str]) -> dict:
    if hashlib.sha256(source_bytes).hexdigest() != expected_sha256:
        raise ValueError("Official source snapshot hash mismatch")
    original = json.loads(source_bytes)
    altered = copy.deepcopy(original)
    target = next(record for record in altered if str(record.get("RecallNumber")) == "17011")
    target["Description"] += " [CONTROLLED ALTERATION]"
    scenarios = {
        "primary_timeout": source_bytes,
        "primary_missing_index": source_bytes,
        "fallback_malformed_json": b"{",
        "fallback_hash_mismatch": json.dumps(altered, ensure_ascii=False).encode("utf-8"),
    }
    runs = []
    for fault, candidate_bytes in scenarios.items():
        integrity_valid = hashlib.sha256(candidate_bytes).hexdigest() == expected_sha256
        for policy in ("no_recovery", "fixed_fallback", "hash_gated_fallback"):
            started = perf_counter()
            records = None
            error = None
            events = []
            if policy == "no_recovery":
                events.append("abstain_after_fault")
            elif policy == "fixed_fallback":
                events.append("fallback_selected_without_validation")
                try:
                    records = json.loads(candidate_bytes)
                except (ValueError, UnicodeError):
                    error = "FALLBACK_PARSE_FAILED"
            else:
                controller = RecoveryController(active_version="primary-retriever")
                controller.warn(fault.upper())
                controller.degrade("PRIMARY_UNAVAILABLE")
                controller.try_fallback("official-snapshot", lambda _: integrity_valid)
                events = [event["action"] for event in controller.events]
                if controller.state == State.MONITORING:
                    try:
                        records = json.loads(candidate_bytes)
                    except (ValueError, UnicodeError):
                        error = "FALLBACK_PARSE_FAILED"
            quality = _quality(records, cases, answers)
            restored = (records is not None and integrity_valid
                        and quality["mean_recall_at_3"] == 1.0
                        and quality["false_citation_count"] == 0)
            runs.append({"fault": fault, "policy": policy,
                         "fallback_integrity_valid": integrity_valid,
                         "fallback_used": records is not None,
                         "error": error,
                         "restoration_criterion_met": restored,
                         "quality": quality,
                         "elapsed_ms_after_logical_fault": round((perf_counter() - started) * 1000, 3),
                         "events": events})
    return {"status": "CONTROLLED_RECOVERY_FAULT_MATRIX_V2",
            "faults": list(scenarios),
            "policies": ["no_recovery", "fixed_fallback", "hash_gated_fallback"],
            "restoration_criterion": "Verified official snapshot, full recall on reviewed positives, no false citations on reviewed negatives",
            "source_sha256": expected_sha256,
            "runs": runs,
            "limitation": "Logical local faults, no actual network wait or production timeout. Timings measure local handling after the injected fault, not detection latency. Five reused review queries; no independent recovery-quality claim."}
