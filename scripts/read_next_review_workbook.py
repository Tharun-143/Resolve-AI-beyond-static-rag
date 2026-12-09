"""Validate the next pilot workbook and export its provisional answers."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook


ELIGIBILITY = [
    (3, "20220109-B5CC4-2147358089"),
    (4, "20260706-F2BE9-2147314356"),
    (7, "20241209-6046C-5047322"),
    (36, "20170425-5528C-2147404031"),
    (37, "20251231-45689-2147325009"),
    (38, "20260624-53E4F-2147315460"),
    (74, "20150914-73FCF-2147428427"),
    (80, "20170606-1A220-1669300"),
]
HAZARD = [
    (1, "20111208-5303F-2147472553"),
    (16, "20180609-DAD1B-2147387455"),
    (17, "20150506-2FA58-2147433177"),
    (18, "20120127-D7A15-2147470904"),
    (21, "20260922-81F8A-2147309362"),
    (25, "20250226-62646-2147332885"),
    (30, "20260617-1A1B4-2147316451"),
    (32, "20260430-557D3-2147319916"),
    (35, "20151121-FED30-2147426480"),
    (44, "20180109-C529E-2147393876"),
    (47, "20260907-44574-2147310465"),
    (49, "20170902-D6F26-2147397712"),
    (53, "20170302-FF06B-1639332"),
    (57, "20220912-7C62D-2147353902"),
    (61, "20260906-53545-2147310502"),
    (66, "20250228-A7F16-2147332844"),
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalized(value: object) -> str:
    return str(value or "").strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", type=Path, required=True)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reviewer", default="TA")
    args = parser.parse_args()

    with args.queue.open(encoding="utf-8", newline="") as stream:
        source = {row["report_id"]: row for row in csv.DictReader(stream)}
    if len(source) != 80:
        raise ValueError("Expected 80 unique pilot records")
    workbook = load_workbook(args.workbook, read_only=True, data_only=True)
    if workbook.sheetnames != ["Phone eligibility", "Hazard pilot"]:
        raise ValueError("Review tabs were changed")
    elig_sheet, hazard_sheet = (workbook[name] for name in workbook.sheetnames)
    if [normalized(elig_sheet.cell(6, col).value) for col in range(1, 9)] != [
        "Pilot #", "Answer", "Prior answer", "Reported product", "Model", "Incident summary", "Report ID", "Optional note"
    ]:
        raise ValueError("Phone eligibility columns were changed")
    if [normalized(hazard_sheet.cell(6, col).value) for col in range(1, 8)] != [
        "Pilot #", "Code", "Reported product", "Model", "Incident summary", "Report ID", "Optional note"
    ]:
        raise ValueError("Hazard pilot columns were changed")
    eligibility_responses = []
    hazard_responses = []
    for sheet, specs, allowed, result, product_col, model_col, id_col, note_col in [
        (elig_sheet, ELIGIBILITY, {"S", "N", "?"}, eligibility_responses, 4, 5, 7, 8),
        (hazard_sheet, HAZARD, {"H", "F", "E", "P", "B", "O", "?"}, hazard_responses, 3, 4, 6, 7),
    ]:
        for offset, (pilot_no, report_id) in enumerate(specs, 7):
            row = source[report_id]
            if (sheet.cell(offset, 1).value != pilot_no
                    or normalized(sheet.cell(offset, id_col).value) != report_id
                    or normalized(sheet.cell(offset, product_col).value) != normalized(row["product_description_excerpt"])
                    or normalized(sheet.cell(offset, model_col).value) != normalized(row["model_excerpt"])):
                raise ValueError(f"Source field or row mismatch at {sheet.title} row {offset}")
            answer = normalized(sheet.cell(offset, 2).value).upper()
            if answer not in allowed:
                raise ValueError(f"Missing or invalid answer at {sheet.title} row {offset}")
            result.append({"pilot_no": pilot_no, "report_id": report_id, "answer": answer,
                           "note": normalized(sheet.cell(offset, note_col).value)})
        if sheet.cell(len(specs) + 7, 1).value is not None:
            raise ValueError(f"Unexpected extra row on {sheet.title}")

    payload = {
        "reviewer": args.reviewer,
        "status": "provisional_summary_only",
        "workbook_sha256": sha256(args.workbook),
        "queue_sha256": sha256(args.queue),
        "eligibility_responses": eligibility_responses,
        "hazard_responses": hazard_responses,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2)
        stream.write("\n")
    print(json.dumps({
        "eligibility": dict(Counter(r["answer"] for r in eligibility_responses)),
        "hazard": dict(Counter(r["answer"] for r in hazard_responses)),
        "workbook_sha256": payload["workbook_sha256"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
