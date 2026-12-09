"""Append-only local review decisions for immutable CPSC queues."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ELIGIBILITY = {"yes", "no", "uncertain"}
EXCLUSIONS = {"accessory", "toy", "unrelated_product", "context_mention", "other"}
UNCERTAIN_REASONS = {"insufficient_product_detail", "ambiguous_role", "other"}
DECISION_FIELDS = ("human_eligible", "exclusion_reason", "reviewer", "hazard_label", "adjudication_status")


def queue_data(path: Path) -> tuple[list[dict], str]:
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    ids = [row.get("report_id", "").strip() for row in rows]
    if not rows or not all(ids) or len(ids) != len(set(ids)):
        raise ValueError("Queue must have unique nonempty report IDs")
    return rows, hashlib.sha256(path.read_bytes()).hexdigest()


def validate_decision(decision: dict) -> None:
    label = decision.get("human_eligible", "")
    reason = decision.get("exclusion_reason", "")
    reviewer = decision.get("reviewer", "").strip()
    hazard = decision.get("hazard_label", "").strip()
    final = decision.get("adjudication_status", "")
    if label not in ELIGIBILITY or not reviewer or any(c in reviewer for c in "\r\n,;\t"):
        raise ValueError("Use yes/no/uncertain and a short reviewer code")
    if label == "yes" and reason:
        raise ValueError("Eligible report cannot have an exclusion reason")
    if label == "no" and reason not in EXCLUSIONS:
        raise ValueError("Excluded report needs a controlled exclusion reason")
    if label == "uncertain" and reason not in UNCERTAIN_REASONS:
        raise ValueError("Uncertain report needs a controlled uncertainty reason")
    if label != "yes" and hazard:
        raise ValueError("Only eligible reports may have a hazard label")
    if final not in {"", "final"} or (final == "final" and label == "uncertain"):
        raise ValueError("Only resolved decisions may be final")


def load_events(path: Path, queue_hash: str, allowed_ids: set[str]) -> list[dict]:
    if not path.exists():
        return []
    events = []
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            event = json.loads(line)
            if event.get("queue_sha256") != queue_hash or event.get("report_id") not in allowed_ids:
                raise ValueError(f"Event {line_number} does not match this queue")
            validate_decision(event)
            events.append(event)
    return events


def append_decision(queue: Path, log: Path, report_id: str, decision: dict) -> dict:
    rows, queue_hash = queue_data(queue)
    allowed_ids = {row["report_id"].strip() for row in rows}
    if report_id not in allowed_ids:
        raise ValueError("Report ID is not in the queue")
    validate_decision(decision)
    load_events(log, queue_hash, allowed_ids)
    event = {"at_utc": datetime.now(timezone.utc).isoformat(),
             "queue_sha256": queue_hash, "report_id": report_id,
             **{field: decision.get(field, "") for field in DECISION_FIELDS}}
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, sort_keys=True) + "\n")
    return event


def latest_decisions(queue: Path, log: Path) -> tuple[list[dict], dict[str, dict]]:
    rows, queue_hash = queue_data(queue)
    allowed_ids = {row["report_id"].strip() for row in rows}
    latest = {}
    for event in load_events(log, queue_hash, allowed_ids):
        latest[event["report_id"]] = event
    return rows, latest


def progress(queue: Path, log: Path) -> dict:
    rows, latest = latest_decisions(queue, log)
    by_stratum = Counter()
    labels = Counter()
    final = 0
    for row in rows:
        rid = row["report_id"].strip()
        if rid in latest:
            by_stratum[row.get("stratum") or row.get("probe_stratum") or "UNKNOWN"] += 1
            labels[latest[rid]["human_eligible"]] += 1
            final += latest[rid]["adjudication_status"] == "final"
    return {"queue_rows": len(rows), "reviewed": len(latest),
            "remaining": len(rows) - len(latest), "final": final,
            "eligibility_counts": dict(labels), "reviewed_by_stratum": dict(sorted(by_stratum.items())),
            "status": "COMPLETE_FINAL" if final == len(rows) else "REVIEW_IN_PROGRESS"}


def export_review(queue: Path, log: Path, output: Path, require_final: bool = False) -> dict:
    rows, latest = latest_decisions(queue, log)
    if require_final and (len(latest) != len(rows) or any(e["adjudication_status"] != "final" for e in latest.values())):
        raise ValueError("All queue rows require final decisions before final export")
    fields = list(rows[0])
    fields.extend(field for field in DECISION_FIELDS if field not in fields)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for source in rows:
            row = {**source}
            event = latest.get(source["report_id"].strip())
            if event:
                row.update({field: event[field] for field in DECISION_FIELDS})
            writer.writerow(row)
    return {"output": str(output), **progress(queue, log)}
