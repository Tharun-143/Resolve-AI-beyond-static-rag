"""Profile cached official snapshots without publishing record-level narratives."""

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

ROOT = Path(__file__).resolve().parents[1]
CRITICAL = [
    "Report No.", "Report Date", "Publication Date", "Product Description",
    "Product Category", "Product Sub Category", "Product Type", "Brand",
    "Model Name or Number", "Incident Description", "(Primary) Victim Severity",
]


def profile_cpsc(zip_path: Path) -> dict:
    missing = Counter()
    severity = Counter()
    product_types = Counter()
    report_ids = set()
    duplicate_ids = 0
    bad_width = 0
    rows = 0
    publication_dates = []
    report_dates = []
    with zipfile.ZipFile(zip_path) as zf, zf.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        first = next(reader)
        header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
        incident_header = header[:]
        for values in reader:
            rows += 1
            if len(values) != len(header):
                bad_width += 1
                continue
            row = dict(zip(header, values))
            for field in CRITICAL:
                if not (row.get(field) or "").strip():
                    missing[field] += 1
            rid = (row.get("Report No.") or "").strip()
            if rid:
                if rid in report_ids:
                    duplicate_ids += 1
                report_ids.add(rid)
            severity[(row.get("(Primary) Victim Severity") or "").strip() or "MISSING"] += 1
            product_types[(row.get("Product Type") or "").strip() or "MISSING"] += 1
            for field, bucket in [("Publication Date", publication_dates), ("Report Date", report_dates)]:
                try:
                    bucket.append(datetime.strptime(row[field].strip(), "%m/%d/%Y").date().isoformat())
                except (ValueError, KeyError):
                    pass
        recall_rows = 0
        repair_rows = 0
        recall_missing = Counter()
        repair_missing = Counter()
        recall_bad_width = 0
        recall_header = None
        repair_header = None
        with zf.open("Recalls.csv") as raw:
            reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
            first = next(reader)
            header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
            for values in reader:
                if values[:3] == ["Title", "Date", "Summary"] and values[-1] in {"Repair Number", "Recall URL"}:
                    header = values
                    continue
                if len(values) != len(header):
                    recall_bad_width += 1
                    continue
                row = dict(zip(header, values))
                if "Repair Number" in header:
                    repair_rows += 1
                    repair_header = header
                    missing_bucket = repair_missing
                elif "Recall Number" in header and "Recall URL" in header:
                    recall_rows += 1
                    recall_header = header
                    missing_bucket = recall_missing
                else:
                    recall_bad_width += 1
                    continue
                for field in header:
                    if not (row.get(field) or "").strip():
                        missing_bucket[field] += 1
    return {
        "source": "CPSC SaferProducts public database export",
        "incident_rows": rows, "incident_columns": incident_header,
        "bad_width_rows": bad_width, "distinct_nonempty_report_ids": len(report_ids),
        "duplicate_report_ids": duplicate_ids,
        "critical_missing_counts": {k: missing[k] for k in CRITICAL},
        "source_severity_values": severity.most_common(),
        "top_product_types": product_types.most_common(20),
        "publication_date_min": min(publication_dates) if publication_dates else None,
        "publication_date_max": max(publication_dates) if publication_dates else None,
        "parsed_publication_dates": len(publication_dates),
        "report_date_min": min(report_dates) if report_dates else None,
        "report_date_max": max(report_dates) if report_dates else None,
        "parsed_report_dates": len(report_dates),
        "recall_rows": recall_rows, "recall_columns": recall_header,
        "recall_missing_counts": dict(recall_missing),
        "repair_rows": repair_rows, "repair_columns": repair_header,
        "repair_missing_counts": dict(repair_missing),
        "recall_file_bad_width_rows": recall_bad_width,
        "interpretation": "Source severity is a reported outcome field, not an expert hazard or resolution label. Counts are reports, not population incidence rates.",
    }


def profile_fcc(schema_path: Path, sample_path: Path) -> dict:
    columns = json.loads(schema_path.read_text(encoding="utf-8"))
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    fields = [c.get("fieldName") for c in columns if c.get("fieldName") and not c["fieldName"].startswith(":@")]
    sampled = ["id", "ticket_created", "issue_type", "method", "issue"]
    return {
        "source": "FCC CGB Consumer Complaints Data 3xyp-aqkj",
        "schema_fields": fields,
        "sample_size": len(sample),
        "sample_missing_counts": {k: sum(not str(r.get(k, "")).strip() for r in sample) for k in sampled},
        "sample_distinct_counts": {k: len({str(r.get(k, "")) for r in sample if str(r.get(k, "")).strip()}) for k in sampled},
        "sample_issue_length": {
            "min": min((len(str(r.get("issue", ""))) for r in sample), default=None),
            "max": max((len(str(r.get("issue", ""))) for r in sample), default=None),
        },
        "sampling_limit": "Latest 100 IDs selected; not a random or representative FCC sample.",
        "narrative_availability": "NO_PUBLIC_NARRATIVE_FIELD_IN_PUBLISHED_SCHEMA",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpsc-snapshot", required=True)
    parser.add_argument("--fcc-snapshot", required=True)
    args = parser.parse_args()
    cpsc_dir = ROOT / "data" / "raw" / "cpsc" / args.cpsc_snapshot
    fcc_dir = ROOT / "data" / "raw" / "fcc" / args.fcc_snapshot
    cpsc_manifest = json.loads((cpsc_dir / "manifest.json").read_text(encoding="utf-8"))
    fcc_schema_manifest = json.loads((fcc_dir / "schema" / "manifest.json").read_text(encoding="utf-8"))
    fcc_sample_manifest = json.loads((fcc_dir / "sample" / "manifest.json").read_text(encoding="utf-8"))
    cpsc_zip = cpsc_dir / "SPDB.zip"
    if hashlib.sha256(cpsc_zip.read_bytes()).hexdigest() != cpsc_manifest["sha256"]:
        raise ValueError("CPSC snapshot hash mismatch")
    out = ROOT / "reports" / "data_audit" / f"milestone2_{args.cpsc_snapshot}_v3.json"
    report = {
        "status": "EXECUTED",
        "cpsc_snapshot_sha256": cpsc_manifest["sha256"],
        "fcc_schema_sha256": fcc_schema_manifest["sha256"],
        "fcc_sample_sha256": fcc_sample_manifest["sha256"],
        "cpsc": profile_cpsc(cpsc_zip),
        "fcc": profile_fcc(fcc_dir / "schema" / "columns.json", fcc_dir / "sample" / "sample.json"),
    }
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"report": str(out), "cpsc_rows": report["cpsc"]["incident_rows"],
                      "cpsc_recall_rows": report["cpsc"]["recall_rows"],
                      "fcc_sample_size": report["fcc"]["sample_size"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
