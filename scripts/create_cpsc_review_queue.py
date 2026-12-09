"""Create a privacy-minimized stratified review queue for smartphone eligibility."""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import re
import zipfile
from collections import defaultdict
from pathlib import Path

from resolve_ai.audit import SMARTPHONE_TERMS

ROOT = Path(__file__).resolve().parents[1]
PRODUCT_FIELDS = ("Product Description", "Product Sub Category", "Product Type", "Model Name or Number")


def safe_excerpt(text: str) -> str:
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[EMAIL]", text)
    text = re.sub(r"\b(?:\+?1[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]?\d{4}\b", "[PHONE]", text)
    text = re.sub(r"\b(?:IMEI|S/N|SN|serial(?: number)?)\s*[:#]?\s*[A-Z0-9-]{6,}\b", "[IDENTIFIER]", text, flags=re.I)
    text = re.sub(r"\b\d{10,}\b", "[LONG_NUMBER]", text)
    return " ".join(text.split())[:160]


def build_queue(zip_path: Path, per_stratum: int = 20, seed: int = 250014, all_records: bool = False):
    groups = defaultdict(list)
    with zipfile.ZipFile(zip_path) as zf, zf.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        next(reader)  # official disclaimer
        header = next(reader)
        for values in reader:
            if len(values) != len(header):
                continue
            row = dict(zip(header, values))
            product_text = " ".join(row.get(f, "") for f in PRODUCT_FIELDS)
            product_hit = bool(SMARTPHONE_TERMS.search(product_text))
            incident_hit = bool(SMARTPHONE_TERMS.search(row.get("Incident Description", "")))
            telephone_type = "Telephones or Telephone Accessories" in row.get("Product Type", "")
            if product_hit and telephone_type:
                stratum = "product_keyword_telephone_type"
            elif product_hit:
                stratum = "product_keyword_other_type"
            elif incident_hit:
                stratum = "incident_only_keyword"
            elif telephone_type:
                stratum = "telephone_type_without_keyword"
            else:
                continue
            groups[stratum].append({
                "report_id": row.get("Report No.", ""),
                "publication_date": row.get("Publication Date", ""),
                "stratum": stratum,
                "product_category": row.get("Product Category", ""),
                "product_type": row.get("Product Type", ""),
                "product_description_excerpt": safe_excerpt(row.get("Product Description", "")),
                "model_excerpt": safe_excerpt(row.get("Model Name or Number", "")),
                "human_eligible": "",
                "exclusion_reason": "",
                "reviewer": "",
                "hazard_label": "",
                "adjudication_status": "",
            })
    rng = random.Random(seed)
    selected = []
    for stratum in sorted(groups):
        selected.extend(groups[stratum] if all_records else rng.sample(groups[stratum], min(per_stratum, len(groups[stratum]))))
    rng.shuffle(selected)
    return selected, {"seed": seed, "per_stratum_target": per_stratum,
                      "population_counts": {k: len(v) for k, v in sorted(groups.items())},
                      "selected_counts": {k: sum(r["stratum"] == k for r in selected) for k in sorted(groups)},
                      "eligibility_rule": "Smartphone handset itself is the reported product, including an integrated battery. Exclude chargers, phone cases, toys, furniture, stickers, and mere mentions of a phone. Ambiguous cases require original-record review.",
                      "status": "UNANNOTATED_FULL_QUEUE" if all_records else "UNANNOTATED_REVIEW_QUEUE"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--per-stratum", type=int, default=20)
    parser.add_argument("--all", action="store_true", dest="all_records", help="Emit all candidates after pilot review")
    args = parser.parse_args()
    zip_path = ROOT / "data" / "raw" / "cpsc" / args.snapshot / "SPDB.zip"
    selected, metadata = build_queue(zip_path, args.per_stratum, all_records=args.all_records)
    stem = "cpsc_full_annotation_queue" if args.all_records else "cpsc_review_queue"
    out = ROOT / "reports" / "data_audit" / f"{stem}_{args.snapshot}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(selected[0]))
        writer.writeheader()
        writer.writerows(selected)
    metadata["source_snapshot"] = args.snapshot
    metadata["source_zip"] = str(zip_path)
    (out.with_suffix(".json")).write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"queue": str(out), **metadata}, indent=2))


if __name__ == "__main__":
    main()
