"""Conservative feasibility audits; missing evidence stays unknown."""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

NARRATIVE_TERMS = re.compile(r"\b(narrative|complaint text|description of (the )?(complaint|incident)|incident description)\b", re.I)
SMARTPHONE_TERMS = re.compile(r"\b(smart\s?phone|cell\s?phone|mobile\s?phone|iphone|galaxy phone|pixel phone)\b", re.I)


def audit_fcc_schema(columns: list[dict], sample: list[dict]) -> dict:
    fields = [{"name": x.get("name"), "field": x.get("fieldName"), "type": x.get("dataTypeName")}
              for x in columns if x.get("fieldName") and not str(x["fieldName"]).startswith(":@")]
    candidates = [x for x in fields if NARRATIVE_TERMS.search(f"{x['name']} {x['field']}")]
    safe_fields = {"id", "ticket_created", "issue_type", "method", "issue"}
    unexpected = sorted(set().union(*(row.keys() for row in sample)) - safe_fields) if sample else []
    return {
        "source": "FCC CGB dataset 3xyp-aqkj",
        "published_fields": fields,
        "narrative_field_candidates": candidates,
        "sample_records": len(sample),
        "sample_unexpected_fields": unexpected,
        "sample_issue_nonempty": sum(bool(str(x.get("issue", "")).strip()) for x in sample),
        "narrative_gate": "REVIEW_REQUIRED" if candidates else "PROVISIONAL_FAIL_NO_PUBLIC_NARRATIVE_FIELD",
        "interpretation": "Issue/category labels are not individual free-text complaint narratives. A schema-only finding does not describe private FCC submissions.",
    }


def inspect_cpsc_zip(path: Path) -> dict:
    """Inspect archive names and bounded CSV headers without extracting files."""
    with zipfile.ZipFile(path) as zf:
        members = []
        for info in zf.infolist():
            name = info.filename
            if name.startswith("/") or ".." in Path(name.replace("\\", "/")).parts:
                raise ValueError(f"Unsafe ZIP member: {name}")
            members.append({"name": name, "bytes_uncompressed": info.file_size, "bytes_compressed": info.compress_size})
        csv_headers = []
        for info in zf.infolist():
            if info.filename.lower().endswith(".csv") and info.file_size:
                with zf.open(info) as stream:
                    reader = csv.reader(io.TextIOWrapper(stream, encoding="utf-8-sig", errors="replace", newline=""))
                    first = next(reader)
                    header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
                csv_headers.append({"name": info.filename, "header": header})
        return {"archive_members": members, "csv_headers": csv_headers,
                "smartphone_coverage": "NOT_MEASURED", "note": "Archive inspection is not a row-level smartphone eligibility audit."}


def audit_cpsc_archive(path: Path) -> dict:
    """Stream official incident rows; count candidates without publishing narratives."""
    counters = Counter()
    years = Counter()
    candidate_years = Counter()
    categories = Counter()
    candidate_categories = Counter()
    candidate_types = Counter()
    candidate_ids = []
    seen_ids = set()
    with zipfile.ZipFile(path) as zf, zf.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        first = next(reader)
        header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
        if "Report No." not in header or "Incident Description" not in header:
            raise ValueError("Unexpected CPSC incident schema")
        for values in reader:
            counters["rows"] += 1
            if len(values) != len(header):
                counters["bad_width"] += 1
                continue
            row = dict(zip(header, values))
            rid = row["Report No."].strip()
            if not rid:
                counters["missing_id"] += 1
            elif rid in seen_ids:
                counters["duplicate_id"] += 1
            else:
                seen_ids.add(rid)
            date = row.get("Publication Date", "").strip()
            try:
                year = str(datetime.strptime(date, "%m/%d/%Y").year)
            except ValueError:
                counters["invalid_publication_date"] += 1
                year = "UNKNOWN"
            years[year] += 1
            category = row.get("Product Category", "").strip() or "UNKNOWN"
            categories[category] += 1
            product_fields = ["Product Description", "Product Sub Category", "Product Type", "Model Name or Number"]
            product_text = " ".join(row.get(field) or "" for field in product_fields)
            incident_text = row.get("Incident Description") or ""
            if SMARTPHONE_TERMS.search(product_text):
                counters["product_field_candidates"] += 1
                candidate_years[year] += 1
                candidate_categories[category] += 1
                candidate_types[row.get("Product Type", "").strip() or "UNKNOWN"] += 1
                if len(candidate_ids) < 100:
                    candidate_ids.append(rid)
            elif SMARTPHONE_TERMS.search(incident_text):
                counters["incident_only_mentions"] += 1
            if not incident_text.strip():
                counters["missing_incident_text"] += 1
    return {
        "status": "CANDIDATE_SCREEN_EXECUTED",
        "incident_columns": header,
        "counts": dict(counters),
        "publication_year_counts": dict(sorted(years.items())),
        "candidate_year_counts": dict(sorted(candidate_years.items())),
        "top_product_categories": categories.most_common(20),
        "candidate_product_categories": candidate_categories.most_common(),
        "candidate_product_types": candidate_types.most_common(20),
        "first_100_candidate_report_ids": candidate_ids,
        "candidate_precision": None,
        "candidate_recall": None,
        "gate_a": "PENDING_STRATIFIED_MANUAL_REVIEW_AND_LABEL_AUDIT",
        "note": "Keyword candidates are not validated smartphone records. Report IDs are for controlled local review; incident narratives are not copied into this report.",
    }


def audit_cpsc_csv_sample(path: Path, text_fields: list[str], limit: int = 10000) -> dict:
    """Candidate keyword screen only; manual inclusion review is still required."""
    count = 0
    matches = 0
    examples = []
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as stream:
        reader = csv.DictReader(stream)
        available = [f for f in text_fields if f in (reader.fieldnames or [])]
        if not available:
            raise ValueError("No declared candidate text fields found")
        for row in reader:
            if count >= limit:
                break
            count += 1
            text = " ".join(row.get(field) or "" for field in available)
            if SMARTPHONE_TERMS.search(text):
                matches += 1
                if len(examples) < 10:
                    examples.append({"row_number": count, "matched_field_names": [f for f in available if SMARTPHONE_TERMS.search(row.get(f) or "")]})
    return {"screened_rows": count, "candidate_matches": matches, "fields_used": available,
            "sampled_match_locations": examples, "status": "UNREVIEWED_CANDIDATES", "precision": None, "recall": None}
