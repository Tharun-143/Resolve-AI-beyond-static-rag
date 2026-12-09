"""Validate the completed blind late-period review workbook."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook


def value(cell) -> str:
    return str(cell.value or "").strip()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", required=True, type=Path)
    parser.add_argument("--queue", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--reviewer", default="TA")
    args = parser.parse_args()

    with args.queue.open(encoding="utf-8", newline="") as stream:
        queue = list(csv.DictReader(stream))
    if len(queue) != 50 or len({row["report_id"] for row in queue}) != 50:
        raise ValueError("Expected 50 unique source reports")
    workbook = load_workbook(args.workbook, read_only=True, data_only=True)
    if workbook.sheetnames != ["Review"]:
        raise ValueError("Review workbook tabs changed")
    sheet = workbook["Review"]
    if [value(sheet.cell(6, column)) for column in range(1, 8)] != [
        "Case", "Answer", "Reported product", "Model", "Product type", "Report ID", "Optional note"
    ]:
        raise ValueError("Review columns changed")
    responses = []
    for index, source in enumerate(queue, 1):
        row_number = index + 6
        expected = [f"L{index}", source["product_description_excerpt"].strip(),
                    source["model_excerpt"].strip(), source["product_type"].strip(),
                    source["report_id"].strip()]
        observed = [value(sheet.cell(row_number, column)) for column in (1, 3, 4, 5, 6)]
        if observed != expected:
            raise ValueError(f"Source fields or case order changed at L{index}")
        answer = value(sheet.cell(row_number, 2)).upper()
        if answer not in {"S", "N", "?"}:
            raise ValueError(f"Missing or invalid answer at L{index}")
        responses.append({"report_id": source["report_id"], "answer": answer,
                          "note": value(sheet.cell(row_number, 7))})
    if sheet.cell(57, 1).value is not None:
        raise ValueError("Unexpected extra review row")

    payload = {"reviewer": args.reviewer, "status": "provisional_excerpt_only",
               "source": "Completed Smartphone_Final_Review_50.xlsx",
               "workbook_sha256": sha256(args.workbook),
               "queue_sha256": sha256(args.queue), "responses": responses}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"reviewed": len(responses),
                      "answer_counts": dict(Counter(item["answer"] for item in responses)),
                      "workbook_sha256": payload["workbook_sha256"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
