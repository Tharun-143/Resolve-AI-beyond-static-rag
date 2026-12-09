"""Controlled comparison of no recovery, fixed fallback, and hash-gated fallback."""

from __future__ import annotations

import copy
import hashlib
import json
from time import perf_counter

from .rag_v2 import answer_from_recalls_v2
from .recovery import RecoveryController, State


def _quality(records: list[dict] | None, cases: list[dict], answers: dict[str, str]) -> dict:
    positive = negative = hits = correct_abstentions = false_citations = 0
    for case in cases:
        label = answers[case["id"]]
        if label == "UNSURE":
            continue
        expected = ({"16266", "17011"} if label == "BOTH" else
                    set() if label == "NONE" else {label})
        result = (answer_from_recalls_v2(records, case["query"], model=case.get("model"))
                  if records is not None else {"citations": []})
        returned = {citation["recall_number"] for citation in result["citations"]}
        if expected:
            positive += 1
            hits += len(expected & returned) / len(expected)
        else:
            negative += 1
            correct_abstentions += not returned
            false_citations += bool(returned)
    return {"answerable_cases": positive, "unanswerable_cases": negative,
            "mean_recall_at_3": hits / positive if positive else None,
            "unanswerable_abstention_rate": correct_abstentions / negative if negative else None,
            "false_citation_count": false_citations}


def run_matrix(source_bytes: bytes, expected_source_sha256: str,
               cases: list[dict], answers: dict[str, str]) -> dict:
    if hashlib.sha256(source_bytes).hexdigest() != expected_source_sha256:
        raise ValueError("Official source snapshot hash mismatch")
    if set(answers) != {case["id"] for case in cases}:
        raise ValueError("Every challenge case requires a human answer")
    original = json.loads(source_bytes)
    altered = copy.deepcopy(original)
    target = next(record for record in altered if str(record.get("RecallNumber")) == "17011")
    target["Description"] = target["Description"] + " [CONTROLLED IN-MEMORY ALTERATION]"
    variants = {"intact_snapshot": source_bytes,
                "altered_snapshot": json.dumps(altered, ensure_ascii=False).encode("utf-8")}
    results = []
    for variant_name, candidate_bytes in variants.items():
        integrity_valid = hashlib.sha256(candidate_bytes).hexdigest() == expected_source_sha256
        for policy in ("no_recovery", "fixed_fallback", "hash_gated_fallback"):
            started = perf_counter()
            events = []
            records = None
            final_state = "degraded"
            if policy == "no_recovery":
                events = [{"action": "abstain_after_primary_outage"}]
            elif policy == "fixed_fallback":
                records = json.loads(candidate_bytes)
                final_state = "monitoring"
                events = [{"action": "fallback_activated_without_integrity_check"}]
            else:
                controller = RecoveryController(active_version="primary-retriever")
                controller.warn("CONTROLLED_PRIMARY_RETRIEVAL_OUTAGE")
                controller.degrade("PRIMARY_QUERY_BLOCKED")
                controller.try_fallback("official-snapshot", lambda _: integrity_valid)
                if controller.state == State.MONITORING:
                    records = json.loads(candidate_bytes)
                final_state = controller.state.value
                events = [{"action": event["action"], "state": event["state"]}
                          for event in controller.events]
            quality = _quality(records, cases, answers)
            results.append({"snapshot_variant": variant_name, "policy": policy,
                            "snapshot_integrity_valid": integrity_valid,
                            "fallback_used": records is not None,
                            "provenance_valid_if_used": integrity_valid if records is not None else None,
                            "final_state": final_state, "quality": quality,
                            "restoration_criterion_met": (records is not None and integrity_valid
                                                          and quality["mean_recall_at_3"] == 1.0
                                                          and quality["false_citation_count"] == 0),
                            "elapsed_ms_local": round((perf_counter() - started) * 1000, 3),
                            "events": events})
    return {"status": "CONTROLLED_RECOVERY_POLICY_COMPARISON",
            "fault": "Primary retrieval unavailable; fallback intact or altered in memory",
            "restoration_criterion": "Verified official snapshot, full recall on reviewed positives, and no false citations on reviewed negatives",
            "source_sha256": expected_source_sha256,
            "runs": results,
            "limitation": "Logical local fault injection on five previously reviewed queries. Not production availability or independent recovery-quality evidence."}
