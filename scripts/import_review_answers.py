"""Import an excerpt-only reviewer batch without marking decisions final."""

from __future__ import annotations

import argparse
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
    if batch.get("status") != "provisional_excerpt_only":
        raise ValueError("Only provisional excerpt-only batches are supported")
    responses = batch["responses"]
    if len(responses) != len({item["report_id"] for item in responses}):
        raise ValueError("Duplicate report ID in answer batch")
    rows, existing = latest_decisions(args.queue, args.log)
    allowed = {row["report_id"] for row in rows}
    answer_labels = {"S": "yes", "N": "no", "?": "uncertain"}
    prepared = []
    for item in responses:
        report_id = item["report_id"]
        if report_id not in allowed or item["answer"] not in answer_labels:
            raise ValueError(f"Invalid report ID or answer: {report_id}")
        decision = {
            "human_eligible": answer_labels[item["answer"]],
            "exclusion_reason": "other" if item["answer"] == "N" else (
                "insufficient_product_detail" if item["answer"] == "?" else ""
            ),
            "reviewer": batch["reviewer"],
            "hazard_label": "",
            "adjudication_status": "",
        }
        validate_decision(decision)
        prior = existing.get(report_id)
        if prior:
            if any(prior.get(key) != value for key, value in decision.items()):
                raise ValueError(f"Existing decision differs for {report_id}")
        prepared.append((report_id, decision, prior is not None))
    imported = 0
    for report_id, decision, already_recorded in prepared:
        if already_recorded:
            continue
        append_decision(args.queue, args.log, report_id, decision)
        imported += 1
    print(json.dumps({"imported": imported, **progress(args.queue, args.log)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
