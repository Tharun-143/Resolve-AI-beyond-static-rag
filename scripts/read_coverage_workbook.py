"""Validate a completed coverage workbook and export provisional answer JSON."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ordered_probe_rows(rows: list[dict]) -> list[dict]:
    ranks: Counter[str] = Counter()
    indexed = []
    for original_index, row in enumerate(rows):
        stratum = row["probe_stratum"]
        ranks[stratum] += 1
        indexed.append((int((ranks[stratum] - 1) / 5), original_index, row))
    if len(ranks) != 4 or any(count != 15 for count in ranks.values()):
        raise ValueError("Expected four probe strata with 15 records each")
    return [row for _, _, row in sorted(indexed)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", type=Path, required=True)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reviewer", required=True)
    args = parser.parse_args()

    with args.queue.open(encoding="utf-8", newline="") as stream:
        queue = list(csv.DictReader(stream))
    if len(queue) != 60 or len({row["report_id"] for row in queue}) != 60:
        raise ValueError("Expected 60 unique probe records")
    expected = ordered_probe_rows(queue)
    workbook = load_workbook(args.workbook, read_only=True, data_only=True)
    if "Review" not in workbook.sheetnames:
        raise ValueError("Missing Review sheet")
    sheet = workbook["Review"]
    if [sheet.cell(5, column).value for column in range(1, 8)] != [
        "Case", "Answer", "Reported product", "Model", "Product type", "Report ID", "Optional note"
    ]:
        raise ValueError("Review columns were changed")
    responses = []
    for index, source in enumerate(expected, 1):
        cells = [sheet.cell(index + 5, column).value for column in range(1, 8)]
        observed = [str(value or "").strip() for value in cells]
        reference = [f"C{index}", observed[1], source["product_description_excerpt"].strip(),
                     source["model_excerpt"].strip(), source["product_type"].strip(), source["report_id"].strip()]
        if observed[:6] != reference:
            raise ValueError(f"Source fields changed or case order mismatch at C{index}")
        answer = observed[1].strip().upper()
        if answer not in {"S", "N", "?"}:
            raise ValueError(f"Missing or invalid answer at C{index}")
        responses.append({"report_id": source["report_id"], "answer": answer})
    if sheet.cell(66, 1).value is not None:
        raise ValueError("Unexpected extra review row")
    payload = {"reviewer": args.reviewer,
               "source": "Completed Smartphone_Coverage_Review_60.xlsx",
               "status": "provisional_excerpt_only",
               "workbook_sha256": sha256(args.workbook),
               "queue_sha256": sha256(args.queue),
               "responses": responses}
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
