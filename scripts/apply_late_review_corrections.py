"""Record user-approved L22/L42 corrections without erasing original responses."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.review import append_decision, latest_decisions, progress


CORRECTIONS = {
    "20260113-DA55B-2147324601": ("yes", "no", "unrelated_product"),
    "20250730-0A254-2147329091": ("no", "yes", ""),
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", required=True, type=Path)
    parser.add_argument("--answers", required=True, type=Path)
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--audit", required=True, type=Path)
    args = parser.parse_args()

    batch = json.loads(args.answers.read_text(encoding="utf-8"))
    if batch["queue_sha256"] != sha256(args.queue):
        raise ValueError("Answer batch does not match queue")
    original = {item["report_id"]: item["answer"] for item in batch["responses"]}
    rows, current = latest_decisions(args.queue, args.log)
    if len(rows) != 50 or len(current) != 50:
        raise ValueError("Expected complete 50-row provisional review")
    pending = []
    for report_id, (before, after, reason) in CORRECTIONS.items():
        if original[report_id] != ("S" if before == "yes" else "N"):
            raise ValueError("Original answer differs from approved correction")
        previous = current[report_id]
        if previous["human_eligible"] == after and previous["adjudication_status"] == "final":
            continue
        if previous["human_eligible"] != before:
            raise ValueError("Current decision differs from approved correction")
        pending.append((report_id, {
            "human_eligible": after,
            "exclusion_reason": reason,
            "reviewer": "TA",
            "hazard_label": "",
            "adjudication_status": "final",
        }))
    for report_id, decision in pending:
        append_decision(args.queue, args.log, report_id, decision)
    audit = {
        "source": "User reply approving N for L22 and S for L42",
        "answer_batch_sha256": sha256(args.answers),
        "workbook_sha256": batch["workbook_sha256"],
        "queue_sha256": batch["queue_sha256"],
        "corrections": [
            {"case": "L22", "report_id": "20260113-DA55B-2147324601", "from": "S", "to": "N",
             "basis": "Full CPSC record describes a fall-detection medical alert device, not a smartphone handset."},
            {"case": "L42", "report_id": "20250730-0A254-2147329091", "from": "N", "to": "S",
             "basis": "Full CPSC record describes a Galaxy A15 handset with an installed swollen battery."},
        ],
    }
    if args.audit.exists():
        if json.loads(args.audit.read_text(encoding="utf-8")) != audit:
            raise ValueError("Existing correction audit differs")
    else:
        args.audit.parent.mkdir(parents=True, exist_ok=True)
        with args.audit.open("x", encoding="utf-8") as stream:
            json.dump(audit, stream, indent=2)
            stream.write("\n")
    print(json.dumps({"new_events": len(pending), **progress(args.queue, args.log)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
