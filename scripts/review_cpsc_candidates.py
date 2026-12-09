"""Print a small reproducible, redacted product-field sample for manual Gate A review."""

import argparse
import csv
import io
import random
import re
import zipfile
from collections import defaultdict
from pathlib import Path

from resolve_ai.audit import SMARTPHONE_TERMS


def clean(text: str) -> str:
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[EMAIL]", text)
    text = re.sub(r"\b(?:\+?1[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]?\d{4}\b", "[PHONE]", text)
    text = re.sub(r"\b(?:IMEI|S/N|SN|serial(?: number)?)\s*[:#]?\s*[A-Z0-9-]{6,}\b", "[IDENTIFIER]", text, flags=re.I)
    text = re.sub(r"\b\d{10,}\b", "[LONG_NUMBER]", text)
    return " ".join(text.split())[:140]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("zip_path", type=Path)
    parser.add_argument("--per-stratum", type=int, default=8)
    args = parser.parse_args()
    groups = defaultdict(list)
    with zipfile.ZipFile(args.zip_path) as zf, zf.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        next(reader)  # published disclaimer
        header = next(reader)
        for values in reader:
            if len(values) != len(header):
                continue
            row = dict(zip(header, values))
            product = " ".join(row.get(f, "") for f in ["Product Description", "Product Sub Category", "Product Type", "Model Name or Number"])
            if not SMARTPHONE_TERMS.search(product):
                continue
            product_type = row.get("Product Type", "")
            stratum = "telephone_type" if "Telephones or Telephone Accessories" in product_type else "other_type"
            groups[stratum].append({
                "report_id": row.get("Report No."),
                "publication_date": row.get("Publication Date"),
                "product_category": row.get("Product Category"),
                "product_type": product_type,
                "product_description": clean(row.get("Product Description", "")),
                "model": clean(row.get("Model Name or Number", "")),
            })
    rng = random.Random(250014)
    for group in sorted(groups):
        print(f"## {group}: {len(groups[group])} candidates")
        for row in rng.sample(groups[group], min(args.per_stratum, len(groups[group]))):
            print(row)


if __name__ == "__main__":
    main()
