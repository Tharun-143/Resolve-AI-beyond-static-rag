"""Check proposed eligibility records against the immutable CPSC source ZIP."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

from scripts.create_cpsc_review_queue import safe_excerpt


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proposal", required=True, type=Path)
    parser.add_argument("--pilot-queue", required=True, type=Path)
    parser.add_argument("--late-queue", required=True, type=Path)
    parser.add_argument("--candidate-index", required=True, type=Path)
    parser.add_argument("--zip", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    with args.proposal.open(encoding="utf-8", newline="") as stream:
        proposal = list(csv.DictReader(stream))
    queues = {}
    for path in (args.pilot_queue, args.late_queue):
        with path.open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                rid = row["report_id"]
                if rid in queues:
                    raise ValueError(f"Report appears in both review queues: {rid}")
                queues[rid] = row
    candidates = {row["source_record_id"]: row for row in
                  map(json.loads, args.candidate_index.read_text(encoding="utf-8").splitlines())}
    selected_ids = {row["report_id"] for row in proposal}
    if len(proposal) != len(selected_ids) or not selected_ids <= queues.keys() or not selected_ids <= candidates.keys():
        raise ValueError("Proposal has duplicate or unknown report IDs")
    group_ids = [candidates[rid]["group_id"] for rid in selected_ids]
    if len(group_ids) != len(set(group_ids)):
        raise ValueError("Proposed review universe contains duplicate groups; inspect manually")
    checked = set()
    with zipfile.ZipFile(args.zip) as archive, archive.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        first = next(reader)
        header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
        for values in reader:
            if len(values) != len(header):
                continue
            source = dict(zip(header, values))
            rid = source.get("Report No.")
            if rid not in selected_ids:
                continue
            if rid in checked:
                raise ValueError(f"Duplicate report ID in official ZIP: {rid}")
            checked.add(rid)
            queue = queues[rid]
            if safe_excerpt(source.get("Product Description", "")) != queue["product_description_excerpt"]:
                raise ValueError(f"Product description changed for {rid}")
            if safe_excerpt(source.get("Model Name or Number", "")) != queue["model_excerpt"]:
                raise ValueError(f"Model changed for {rid}")
            if queue.get("product_type") and safe_excerpt(source.get("Product Type", "")) != queue["product_type"]:
                raise ValueError(f"Product type changed for {rid}")
            published = datetime.strptime(source["Publication Date"], "%m/%d/%Y").date().isoformat()
            if published != candidates[rid]["published_at"]:
                raise ValueError(f"Candidate publication date changed for {rid}")
    if checked != selected_ids:
        raise ValueError("Some proposed records missing from official ZIP")
    report = {
        "status": "SOURCE_ALIGNMENT_PASS_NOT_LABEL_VALIDATION",
        "reviewed_records": len(checked),
        "unique_candidate_groups": len(set(group_ids)),
        "proposed_partitions": dict(Counter(row["proposed_partition"] for row in proposal)),
        "input_sha256": {"proposal": sha256(args.proposal), "pilot_queue": sha256(args.pilot_queue),
                         "late_queue": sha256(args.late_queue),
                         "candidate_index": sha256(args.candidate_index), "official_zip": sha256(args.zip)},
        "limit": "This verifies source identity and dates, not the semantic correctness of every eligibility label.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in report.items() if key != "input_sha256"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
