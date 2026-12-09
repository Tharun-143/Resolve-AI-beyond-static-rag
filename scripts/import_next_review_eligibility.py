"""Append changed provisional eligibility decisions from the next pilot sheet."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.review import append_decision, latest_decisions, progress, validate_decision


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()

    batch = json.loads(args.answers.read_text(encoding="utf-8"))
    if batch.get("status") != "provisional_summary_only":
        raise ValueError("Only provisional summary-only batches are supported")
    if batch.get("queue_sha256") != hashlib.sha256(args.queue.read_bytes()).hexdigest():
        raise ValueError("Answer batch does not match this queue")
    rows, prior = latest_decisions(args.queue, args.log)
    allowed = {row["report_id"] for row in rows}
    responses = batch["eligibility_responses"]
    if len(responses) != 8 or len({item["report_id"] for item in responses}) != 8:
        raise ValueError("Expected eight unique eligibility responses")
    labels = {"S": "yes", "N": "no", "?": "uncertain"}
    pending = []
    for item in responses:
        report_id = item["report_id"]
        answer = item["answer"]
        if report_id not in allowed or answer not in labels:
            raise ValueError("Invalid report ID or answer")
        decision = {
            "human_eligible": labels[answer],
            "exclusion_reason": "other" if answer == "N" else (
                "insufficient_product_detail" if answer == "?" else ""
            ),
            "reviewer": batch["reviewer"],
            "hazard_label": "",
            "adjudication_status": "",
        }
        validate_decision(decision)
        existing = prior.get(report_id)
        if existing is None:
            raise ValueError(f"Pilot decision missing for {report_id}")
        if any(existing[field] != value for field, value in decision.items()):
            pending.append((report_id, decision))
    for report_id, decision in pending:
        append_decision(args.queue, args.log, report_id, decision)
    print(json.dumps({"new_events": len(pending), **progress(args.queue, args.log)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
