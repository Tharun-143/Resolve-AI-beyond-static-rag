"""Sample a blind 2025/2026 smartphone eligibility review set."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import random
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from scripts.create_cpsc_review_queue import safe_excerpt


TARGETS = {
    ("2025", "yes"): 5, ("2025", "no"): 5, ("2025", "uncertain"): 5,
    ("2026", "yes"): 15, ("2026", "no"): 10, ("2026", "uncertain"): 10,
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_queue(index_path: Path, weak_path: Path, pilot_path: Path, zip_path: Path,
                seed: int = 25001406) -> tuple[list[dict], dict]:
    candidates = [json.loads(line) for line in index_path.read_text(encoding="utf-8").splitlines()]
    weak = {row["source_record_id"]: row for row in
            map(json.loads, weak_path.read_text(encoding="utf-8").splitlines())}
    with pilot_path.open(encoding="utf-8", newline="") as stream:
        pilot_ids = {row["report_id"] for row in csv.DictReader(stream)}
    pools = defaultdict(list)
    for candidate in candidates:
        rid = candidate["source_record_id"]
        year = candidate["published_at"][:4]
        if rid in pilot_ids or year not in {"2025", "2026"}:
            continue
        label = weak[rid]["weak_eligibility"]
        pools[(year, label)].append(candidate)
    rng = random.Random(seed)
    selected = []
    for key, target in TARGETS.items():
        pool = sorted(pools[key], key=lambda row: row["source_record_id"])
        if len(pool) < target:
            raise ValueError(f"Insufficient records in {key}: {len(pool)} < {target}")
        selected.extend((row, key) for row in rng.sample(pool, target))
    rng.shuffle(selected)
    chosen = {row["source_record_id"]: (row, key) for row, key in selected}
    if len(chosen) != 50 or set(chosen) & pilot_ids:
        raise ValueError("Late review selection must be 50 unique, unreviewed reports")

    source_rows = {}
    with zipfile.ZipFile(zip_path) as archive, archive.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        first = next(reader)
        header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
        for values in reader:
            if len(values) != len(header):
                continue
            row = dict(zip(header, values))
            rid = row.get("Report No.")
            if rid in chosen:
                source_rows[rid] = row
    if set(source_rows) != set(chosen):
        raise ValueError("Selected report missing from official export")

    output = []
    for candidate, (year, weak_stratum) in selected:
        rid = candidate["source_record_id"]
        source = source_rows[rid]
        output.append({
            "report_id": rid,
            "publication_date": candidate["published_at"],
            "cohort": "validation" if year == "2025" else "test",
            "sampling_stratum": weak_stratum,
            "product_description_excerpt": safe_excerpt(source.get("Product Description", "")),
            "model_excerpt": safe_excerpt(source.get("Model Name or Number", "")),
            "product_type": safe_excerpt(source.get("Product Type", "")),
            "answer": "",
            "reviewer": "",
        })
    metadata = {
        "status": "BLIND_UNANNOTATED",
        "seed": seed,
        "selection": "Stratified random sample by publication year and v6 weak eligibility; weak labels hidden from reviewer; sample metrics cannot estimate population prevalence without weights.",
        "counts": {f"{year}_{label}": count for (year, label), count in
                   sorted(Counter((year, label) for _, (year, label) in selected).items())},
        "input_sha256": {"candidate_index": sha256(index_path), "weak_labels": sha256(weak_path),
                         "pilot_queue": sha256(pilot_path), "official_zip": sha256(zip_path)},
    }
    return output, metadata


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--weak", required=True, type=Path)
    parser.add_argument("--pilot", required=True, type=Path)
    parser.add_argument("--zip", required=True, type=Path)
    parser.add_argument("--queue", required=True, type=Path)
    parser.add_argument("--metadata", required=True, type=Path)
    args = parser.parse_args()
    rows, metadata = build_queue(args.index, args.weak, args.pilot, args.zip)
    args.queue.parent.mkdir(parents=True, exist_ok=True)
    with args.queue.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    metadata["queue_sha256"] = sha256(args.queue)
    with args.metadata.open("x", encoding="utf-8") as stream:
        json.dump(metadata, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"rows": len(rows), "counts": metadata["counts"],
                      "queue_sha256": metadata["queue_sha256"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
