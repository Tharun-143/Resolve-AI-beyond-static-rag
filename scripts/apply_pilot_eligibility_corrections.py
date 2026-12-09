"""Apply the user-approved pilot corrections and exclude an ambiguous phone."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.review import append_decision, latest_decisions, progress


DECISIONS = [
    (3, "20220109-B5CC4-2147358089", "no", "yes", "", "final"),
    (37, "20130403-991B9-2147457337", "no", "yes", "", "final"),
    (70, "20120207-DCAAB-2147470490", "no", "yes", "", "final"),
    (7, "20241209-6046C-5047322", "no", "uncertain", "insufficient_product_detail", ""),
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    args = parser.parse_args()
    rows, current = latest_decisions(args.queue, args.log)
    if len(rows) != 80 or len(current) != 80:
        raise ValueError("Expected completed 80-case pilot")
    for number, report_id, before, after, reason, status in DECISIONS:
        if rows[number - 1]["report_id"] != report_id:
            raise ValueError(f"Pilot case #{number} changed")
        prior = current[report_id]
        if prior["human_eligible"] == after and prior["adjudication_status"] == status:
            continue
        if prior["human_eligible"] != before:
            raise ValueError(f"Current decision changed for #{number}")
        append_decision(args.queue, args.log, report_id, {
            "human_eligible": after,
            "exclusion_reason": reason,
            "reviewer": "TA",
            "hazard_label": "",
            "adjudication_status": status,
        })
    audit = {
        "source": "User approved S corrections for pilot #3, #37, #70 and excluding #7 from the training set",
        "queue_sha256": sha256(args.queue),
        "decisions": [
            {"pilot_no": number, "report_id": report_id, "from": before, "to": after,
             "exclusion_reason": reason, "adjudication_status": status}
            for number, report_id, before, after, reason, status in DECISIONS
        ],
    }
    if args.audit.exists():
        if json.loads(args.audit.read_text(encoding="utf-8")) != audit:
            raise ValueError("Existing audit differs")
    else:
        args.audit.parent.mkdir(parents=True, exist_ok=True)
        with args.audit.open("x", encoding="utf-8") as stream:
            json.dump(audit, stream, indent=2)
            stream.write("\n")
    print(json.dumps(progress(args.queue, args.log), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
