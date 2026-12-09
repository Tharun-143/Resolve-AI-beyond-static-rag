"""Sample records missed by the broad smartphone screen for a human coverage check."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import random
import zipfile
from collections import defaultdict
from pathlib import Path

from resolve_ai.curation import candidate_stratum
from scripts.create_cpsc_review_queue import safe_excerpt

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ["report_id", "publication_date", "probe_stratum", "product_type",
          "product_description_excerpt", "model_excerpt", "human_eligible",
          "reviewer", "review_note"]


def probe_stratum(product_type: str) -> str:
    value = product_type.casefold()
    if "charger" in value or "adapter" in value:
        return "charger_adapter_type"
    if "batter" in value:
        return "battery_type"
    if "computer" in value or "electronic" in value:
        return "computer_electronic_type"
    return "other_type"


def build_probe(zip_path: Path, per_stratum: int = 15, seed: int = 250015) -> tuple[list[dict], dict]:
    groups = defaultdict(list)
    with zipfile.ZipFile(zip_path) as zf, zf.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        first = next(reader)
        header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
        for values in reader:
            if len(values) != len(header):
                continue
            row = dict(zip(header, values))
            if candidate_stratum(row) is not None:
                continue
            stratum = probe_stratum(row.get("Product Type") or "")
            groups[stratum].append({
                "report_id": row.get("Report No.", ""),
                "publication_date": row.get("Publication Date", ""),
                "probe_stratum": stratum,
                "product_type": row.get("Product Type", ""),
                "product_description_excerpt": safe_excerpt(row.get("Product Description", "")),
                "model_excerpt": safe_excerpt(row.get("Model Name or Number", "")),
                "human_eligible": "", "reviewer": "", "review_note": "",
            })
    rng = random.Random(seed)
    selected = []
    for stratum in sorted(groups):
        selected.extend(rng.sample(groups[stratum], min(per_stratum, len(groups[stratum]))))
    rng.shuffle(selected)
    return selected, {"seed": seed, "per_stratum": per_stratum,
                      "population_counts": {k: len(v) for k, v in sorted(groups.items())},
                      "sample_counts": {k: sum(r["probe_stratum"] == k for r in selected) for k in sorted(groups)},
                      "status": "UNANNOTATED_OUTSIDE_SCREEN_PROBE",
                      "interpretation": "This targeted sample can reveal misses but cannot by itself establish full-corpus screen recall."}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--per-stratum", type=int, default=15)
    args = parser.parse_args()
    if not args.snapshot.isalnum() or args.per_stratum < 1:
        parser.error("Use an alphanumeric snapshot and positive per-stratum count")
    source = ROOT / "data" / "raw" / "cpsc" / args.snapshot
    zip_path = source / "SPDB.zip"
    source_hash = json.loads((source / "manifest.json").read_text(encoding="utf-8"))["sha256"]
    if hashlib.sha256(zip_path.read_bytes()).hexdigest() != source_hash:
        raise ValueError("Source snapshot hash mismatch")
    rows, report = build_probe(zip_path, args.per_stratum)
    out = ROOT / "reports" / "data_audit" / f"cpsc_coverage_probe_{args.snapshot}_v2.csv"
    with out.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    report["source_sha256"] = source_hash
    report["queue_sha256"] = hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"queue": str(out), "rows": len(rows), **report}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
