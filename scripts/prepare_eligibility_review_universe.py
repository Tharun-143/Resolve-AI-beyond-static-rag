"""Assemble a non-frozen eligibility annotation proposal from reviewed queues."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from resolve_ai.review import latest_decisions


FIELDS = ("report_id", "human_eligible", "exclusion_reason", "reviewer",
          "adjudication_status", "publication_date", "proposed_partition",
          "review_source", "source_decision_status")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot-queue", required=True, type=Path)
    parser.add_argument("--pilot-log", required=True, type=Path)
    parser.add_argument("--late-queue", required=True, type=Path)
    parser.add_argument("--late-log", required=True, type=Path)
    parser.add_argument("--candidate-index", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--summary", required=True, type=Path)
    args = parser.parse_args()

    pilot, pilot_decisions = latest_decisions(args.pilot_queue, args.pilot_log)
    late, late_decisions = latest_decisions(args.late_queue, args.late_log)
    if len(pilot) != 80 or len(late) != 50 or len(pilot_decisions) != 80 or len(late_decisions) != 50:
        raise ValueError("Expected 80+50 fully answered queues")
    candidate_ids = {json.loads(line)["source_record_id"] for line in
                     args.candidate_index.read_text(encoding="utf-8").splitlines()}
    rows = []
    omitted = Counter()
    for source_name, queue, decisions in (("pilot", pilot, pilot_decisions),
                                          ("late_blind", late, late_decisions)):
        for source in queue:
            rid = source["report_id"]
            if rid not in candidate_ids:
                raise ValueError(f"Reviewed ID absent from candidate index: {rid}")
            year = int(source["publication_date"][-4:] if source_name == "pilot"
                       else source["publication_date"][:4])
            if source_name == "pilot" and year == 2026:
                omitted["old_2026_pilot_excluded_from_test"] += 1
                continue
            decision = decisions[rid]
            if decision["human_eligible"] == "uncertain":
                omitted["unresolved_eligibility"] += 1
                continue
            partition = "train" if year <= 2024 else "validation" if year == 2025 else "test"
            if partition == "test" and source_name != "late_blind":
                raise ValueError("Final test must use only the new blind review set")
            rows.append({
                "report_id": rid,
                "human_eligible": decision["human_eligible"],
                "exclusion_reason": decision["exclusion_reason"],
                "reviewer": decision["reviewer"],
                "adjudication_status": decision["adjudication_status"],
                "publication_date": source["publication_date"],
                "proposed_partition": partition,
                "review_source": source_name,
                "source_decision_status": "final" if decision["adjudication_status"] == "final"
                    else "provisional_excerpt_or_summary",
            })
    if len(rows) != len({row["report_id"] for row in rows}):
        raise ValueError("Review universe contains duplicate records")
    counts = defaultdict(Counter)
    for row in rows:
        counts[row["proposed_partition"]][row["human_eligible"]] += 1
    if set(counts) != {"train", "validation", "test"}:
        raise ValueError("Missing chronological partition")
    if any(set(counts[name]) != {"yes", "no"} for name in counts):
        raise ValueError("A partition lacks one eligibility class")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "status": "ANNOTATION_PROPOSAL_NOT_FROZEN",
        "target": "smartphone_handset_eligibility",
        "cutoffs": {"train_end": "2024-12-31", "validation_end": "2025-12-31"},
        "row_count": len(rows),
        "class_counts": {name: dict(counts[name]) for name in ("train", "validation", "test")},
        "already_final_events": sum(row["adjudication_status"] == "final" for row in rows),
        "omitted": dict(omitted),
        "input_sha256": {"pilot_queue": sha256(args.pilot_queue),
                         "pilot_log": sha256(args.pilot_log),
                         "late_queue": sha256(args.late_queue),
                         "late_log": sha256(args.late_log),
                         "candidate_index": sha256(args.candidate_index)},
        "proposal_csv_sha256": sha256(args.output),
        "note": "Counts support a proposed split only. Most labels remain provisional and no final test evaluation is permitted.",
    }
    with args.summary.open("x", encoding="utf-8") as stream:
        json.dump(summary, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in summary.items()
                      if key not in {"input_sha256", "note"}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
