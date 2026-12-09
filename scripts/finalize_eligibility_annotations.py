"""Promote an approved staged annotation set without changing its labels."""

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
    parser.add_argument("--staged", required=True, type=Path)
    parser.add_argument("--approved-proposal", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--audit", required=True, type=Path)
    args = parser.parse_args()
    proposal = json.loads(args.approved_proposal.read_text(encoding="utf-8"))
    if proposal.get("status") != "READY_FOR_REVIEW":
        raise ValueError("Expected review-ready proposal")
    if proposal.get("input_sha256", {}).get("annotations") != sha256(args.staged):
        raise ValueError("Staged annotations do not match approved proposal")
    if proposal.get("target") != "smartphone_handset_eligibility" or proposal.get("reviewed_count") != 116:
        raise ValueError("Unexpected split target or size")
    with args.staged.open(encoding="utf-8", newline="") as stream:
        staged = list(csv.DictReader(stream))
    if len(staged) != 116 or any(row.get("proposal_only") != "true" for row in staged):
        raise ValueError("Staged annotation rows are incomplete or already promoted")
    fields = [field for field in staged[0] if field != "proposal_only"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in staged:
            promoted = {field: row[field] for field in fields}
            promoted["label_origin"] = "TA_REVIEW_WITH_AI_SOURCE_QA_APPROVED"
            writer.writerow(promoted)
    audit = {
        "approval": "User approved this exact 116-record split in chat on 11 November 2026",
        "reviewer": "TA",
        "staged_sha256": sha256(args.staged),
        "approved_proposal_sha256": sha256(args.approved_proposal),
        "final_annotations_sha256": sha256(args.output),
        "label_changes": 0,
        "limitation": "One human reviewer supplied excerpt-based labels; AI source checks are not a second independent human review.",
    }
    with args.audit.open("x", encoding="utf-8") as stream:
        json.dump(audit, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"final_rows": len(staged), "label_changes": 0,
                      "sha256": audit["final_annotations_sha256"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
