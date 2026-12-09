"""Stage, but do not freeze, the reviewed eligibility labels for split inspection."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proposal", required=True, type=Path)
    parser.add_argument("--source-audit", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    audit = json.loads(args.source_audit.read_text(encoding="utf-8"))
    if audit.get("status") != "SOURCE_ALIGNMENT_PASS_NOT_LABEL_VALIDATION":
        raise ValueError("Source alignment did not pass")
    if audit["input_sha256"]["proposal"] != sha256(args.proposal):
        raise ValueError("Source audit does not match annotation proposal")
    with args.proposal.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 116 or sum(row["adjudication_status"] == "final" for row in rows) != 5:
        raise ValueError("Expected 116 proposed rows and five approved corrections")
    if any(row["human_eligible"] not in {"yes", "no"} or row["reviewer"] != "TA"
           for row in rows):
        raise ValueError("Unresolved or non-TA source decision")
    staged = []
    for row in rows:
        staged.append({
            "report_id": row["report_id"],
            "human_eligible": row["human_eligible"],
            "exclusion_reason": row["exclusion_reason"] or ("other" if row["human_eligible"] == "no" else ""),
            "reviewer": "TA",
            "adjudication_status": "final",
            "label_origin": "TA_REVIEW_SOURCE_QA_STAGED",
            "proposal_only": "true",
        })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(staged[0]))
        writer.writeheader()
        writer.writerows(staged)
    print(json.dumps({"staged_rows": len(staged), "status": "PROPOSAL_ONLY",
                      "sha256": sha256(args.output)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
