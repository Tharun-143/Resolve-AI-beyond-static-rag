"""Privacy-minimized reading of one public CPSC incident from an immutable ZIP."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from pathlib import Path


def safe_excerpt(text: str, limit: int = 140) -> str:
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[EMAIL]", text)
    text = re.sub(r"\b(?:\+?1[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]?\d{4}\b", "[PHONE]", text)
    text = re.sub(r"\b(?:IMEI|S/N|SN|serial(?: number)?)\s*[:#]?\s*[A-Z0-9-]{6,}\b", "[IDENTIFIER]", text, flags=re.I)
    text = re.sub(r"\b\d{10,}\b", "[LONG_NUMBER]", text)
    return " ".join(text.split())[:limit]


def find_incident(zip_path: Path, report_id: str) -> dict | None:
    if not re.fullmatch(r"[A-Za-z0-9-]{5,80}", report_id):
        raise ValueError("Invalid report ID")
    with zipfile.ZipFile(zip_path) as zf, zf.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        first = next(reader)
        header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
        for values in reader:
            if len(values) != len(header):
                continue
            row = dict(zip(header, values))
            if row.get("Report No.") == report_id:
                return {
                    "report_id": report_id,
                    "publication_date": row.get("Publication Date") or None,
                    "product_category": row.get("Product Category") or None,
                    "product_type": row.get("Product Type") or None,
                    "product_description_excerpt": safe_excerpt(row.get("Product Description") or ""),
                    "brand_excerpt": safe_excerpt(row.get("Brand") or ""),
                    "model_excerpt": safe_excerpt(row.get("Model Name or Number") or ""),
                    "evidence_type": "PUBLIC_INCIDENT_ALLEGATION",
                    "narrative_status": "WITHHELD_FROM_CLI_OUTPUT",
                    "source_export": "https://www.saferproducts.gov/SPDB.zip",
                    "product_match": "UNREVIEWED",
                }
    return None


def incident_query(incident: dict) -> str:
    return " ".join(str(incident.get(k) or "") for k in
                    ("brand_excerpt", "model_excerpt", "product_description_excerpt"))
