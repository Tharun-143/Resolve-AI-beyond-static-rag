"""Privacy-minimized CPSC candidate curation before human eligibility review."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from .audit import SMARTPHONE_TERMS

PRODUCT_FIELDS = ("Product Description", "Product Sub Category", "Product Type", "Model Name or Number")
TOKEN = re.compile(r"[a-z0-9]+")


def iso_date(value: str) -> str | None:
    try:
        return datetime.strptime(value.strip(), "%m/%d/%Y").date().isoformat()
    except ValueError:
        return None


def candidate_stratum(row: dict) -> str | None:
    product_text = " ".join(row.get(f) or "" for f in PRODUCT_FIELDS)
    product_hit = bool(SMARTPHONE_TERMS.search(product_text))
    incident_hit = bool(SMARTPHONE_TERMS.search(row.get("Incident Description") or ""))
    telephone_type = "Telephones or Telephone Accessories" in (row.get("Product Type") or "")
    if product_hit and telephone_type:
        return "product_keyword_telephone_type"
    if product_hit:
        return "product_keyword_other_type"
    if incident_hit:
        return "incident_only_keyword"
    if telephone_type:
        return "telephone_type_without_keyword"
    return None


def normalized_tokens(text: str) -> list[str]:
    return TOKEN.findall(text.casefold())


def shingles(words: list[str], n: int = 5) -> set[tuple[str, ...]]:
    return {tuple(words[i:i+n]) for i in range(max(0, len(words)-n+1))}


class Groups:
    def __init__(self, rows: list[dict]):
        self.rows = rows
        self.parent = list(range(len(rows)))

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, a: int, b: int) -> None:
        self.parent[self.find(b)] = self.find(a)

    def assign(self) -> dict:
        """Conservative exact and near-text grouping; no cross-product merges."""
        exact = {}
        inverted = defaultdict(list)
        shingle_sets = []
        near_pairs = 0
        exact_pairs = 0
        for i, row in enumerate(self.rows):
            text = row.pop("_raw_text")
            words = normalized_tokens(text)
            norm = " ".join(words)
            digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()
            row["text_sha256"] = digest
            key = (row["product_type"], row["model_key"], digest)
            if norm and key in exact:
                self.union(i, exact[key])
                exact_pairs += 1
            else:
                exact[key] = i
            sh = shingles(words) if len(words) >= 30 else set()
            candidates = Counter()
            for s in sh:
                if len(inverted[s]) <= 25:
                    candidates.update(inverted[s])
            for j, shared in candidates.items():
                if self.find(i) == self.find(j):
                    continue
                other = self.rows[j]
                if row["product_type"] != other["product_type"]:
                    continue
                if row["model_key"] and other["model_key"] and row["model_key"] != other["model_key"]:
                    continue
                other_sh = shingle_sets[j]
                if min(len(sh), len(other_sh)) < 10 or shared < 0.85 * min(len(sh), len(other_sh)):
                    continue
                similarity = len(sh & other_sh) / len(sh | other_sh)
                if similarity >= 0.85:
                    self.union(i, j)
                    near_pairs += 1
            shingle_sets.append(sh)
            for s in sh:
                inverted[s].append(i)
        roots = defaultdict(list)
        for i, row in enumerate(self.rows):
            roots[self.find(i)].append(row["source_record_id"])
        group_ids = {root: "cpsc-" + hashlib.sha256(min(ids).encode("utf-8")).hexdigest()[:16]
                     for root, ids in roots.items()}
        for i, row in enumerate(self.rows):
            row["group_id"] = group_ids[self.find(i)]
            row.pop("model_key")
        return {"independent_groups": len(roots), "groups_with_multiple_records": sum(len(x)>1 for x in roots.values()),
                "largest_group": max((len(x) for x in roots.values()), default=0),
                "exact_links": exact_pairs, "near_links": near_pairs,
                "algorithm": "exact normalized text or 5-token-shingle Jaccard >=0.85 with product-type/model compatibility; provisional grouping"}


def curate_cpsc_candidates(zip_path: Path, snapshot_id: str) -> tuple[list[dict], dict]:
    rows = []
    quarantine = Counter()
    strata = Counter()
    years = Counter()
    seen_ids = set()
    with zipfile.ZipFile(zip_path) as zf, zf.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        first = next(reader)
        header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
        for values in reader:
            if len(values) != len(header):
                quarantine["bad_width"] += 1
                continue
            row = dict(zip(header, values))
            stratum = candidate_stratum(row)
            if stratum is None:
                continue
            rid = (row.get("Report No.") or "").strip()
            published = iso_date(row.get("Publication Date") or "")
            if not rid:
                quarantine["missing_id"] += 1
                continue
            if rid in seen_ids:
                quarantine["duplicate_id"] += 1
                continue
            if not published:
                quarantine["invalid_publication_date"] += 1
                continue
            seen_ids.add(rid)
            strata[stratum] += 1
            years[published[:4]] += 1
            rows.append({
                "record_id": f"cpsc:{rid}:{snapshot_id}",
                "source": "CPSC_SAFERPRODUCTS",
                "source_record_id": rid,
                "source_url": "https://www.saferproducts.gov/PublicSearch",
                "record_type": "PUBLIC_INCIDENT_ALLEGATION",
                "report_date": iso_date(row.get("Report Date") or ""),
                "published_at": published,
                "ingested_snapshot": snapshot_id,
                "text_original_ref": f"SPDB.zip#IncidentReports.csv:Report No.={rid}",
                "text_redacted": None,
                "redaction_status": "NOT_RELEASED_OR_HUMAN_VERIFIED",
                "product_category": row.get("Product Category") or None,
                "product_type": row.get("Product Type") or None,
                "source_severity": row.get("(Primary) Victim Severity") or None,
                "source_severity_role": "REPORTED_OUTCOME_NOT_EXPERT_LABEL",
                "candidate_stratum": stratum,
                "eligibility_label": None,
                "hazard_label": None,
                "label_origin": None,
                "model_key": " ".join((row.get("Model Name or Number") or "").casefold().split())[:120],
                "_raw_text": row.get("Incident Description") or "",
            })
    groups = Groups(rows).assign()
    return rows, {"source_snapshot": snapshot_id, "candidate_records": len(rows),
                  "stratum_counts": dict(strata), "candidate_year_counts": dict(sorted(years.items())),
                  "quarantine_counts": dict(quarantine), "grouping": groups,
                  "status": "UNVERIFIED_CANDIDATES_NO_LABELS",
                  "privacy_note": "No incident narrative or model identifier is persisted in candidate JSONL. Raw narratives remain in the controlled source ZIP."}
