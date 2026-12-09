"""Command-line acquisition and feasibility audits."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

from .audit import audit_cpsc_archive, audit_fcc_schema, inspect_cpsc_zip
from .incident import find_incident, incident_query
from .grounding import evidence_brief
from .official import fetch_snapshot, new_snapshot_dir, write_json
from .retrieval import search_recalls

ROOT = Path(__file__).resolve().parents[1]
FCC_COLUMNS = "https://opendata.fcc.gov/api/views/3xyp-aqkj/columns.json"
FCC_SAMPLE = "https://opendata.fcc.gov/resource/3xyp-aqkj.json?" + urlencode({
    "$select": "id,ticket_created,issue_type,method,issue", "$order": "id DESC", "$limit": "100"
})
CPSC_EXPORT = "https://www.saferproducts.gov/SPDB.zip"
RECALL_API = "https://www.saferproducts.gov/RestWebServices/Recall"


def audit_fcc() -> int:
    base = new_snapshot_dir(ROOT, "fcc")
    schema_manifest = fetch_snapshot(FCC_COLUMNS, base / "schema", "columns.json", max_bytes=2_000_000)
    sample_manifest = fetch_snapshot(FCC_SAMPLE, base / "sample", "sample.json", max_bytes=2_000_000)
    report = {"status": "BLOCKED", "snapshot_dir": str(base),
              "schema_sha256": schema_manifest.get("sha256"), "sample_sha256": sample_manifest.get("sha256")}
    if schema_manifest["status"] == sample_manifest["status"] == "DOWNLOADED":
        columns = json.loads((base / "schema" / "columns.json").read_text(encoding="utf-8"))
        sample = json.loads((base / "sample" / "sample.json").read_text(encoding="utf-8"))
        report.update(audit_fcc_schema(columns, sample))
        report["status"] = "EXECUTED"
    out = ROOT / "reports" / "data_audit" / f"fcc_{base.name}.json"
    write_json(out, report)
    print(json.dumps({"report": str(out), "status": report["status"],
                      "narrative_gate": report.get("narrative_gate")}, indent=2))
    return 0 if report["status"] == "EXECUTED" else 2


def fetch_cpsc() -> int:
    base = new_snapshot_dir(ROOT, "cpsc")
    manifest = fetch_snapshot(CPSC_EXPORT, base, "SPDB.zip", max_bytes=512 * 1024 * 1024, timeout=90)
    report = {"status": manifest["status"], "snapshot_dir": str(base), "sha256": manifest.get("sha256")}
    if manifest["status"] == "DOWNLOADED":
        try:
            report.update(inspect_cpsc_zip(base / "SPDB.zip"))
            report["status"] = "ARCHIVE_INSPECTED"
        except (OSError, ValueError) as exc:
            report["status"] = "ARCHIVE_INSPECTION_FAILED"
            report["error"] = str(exc)
    else:
        report["attempts"] = manifest["attempts"]
    out = ROOT / "reports" / "data_audit" / f"cpsc_{base.name}.json"
    write_json(out, report)
    print(json.dumps({"report": str(out), "status": report["status"],
                      "members": len(report.get("archive_members", []))}, indent=2))
    return 0 if report["status"] == "ARCHIVE_INSPECTED" else 2


def audit_cpsc(snapshot: str) -> int:
    path = ROOT / "data" / "raw" / "cpsc" / snapshot / "SPDB.zip"
    if not path.is_file():
        raise FileNotFoundError(path)
    report = audit_cpsc_archive(path)
    report["snapshot_dir"] = str(path.parent)
    report["archive_sha256"] = json.loads((path.parent / "manifest.json").read_text(encoding="utf-8"))["sha256"]
    out = ROOT / "reports" / "data_audit" / f"cpsc_rows_{snapshot}.json"
    write_json(out, report)
    print(json.dumps({"report": str(out), "status": report["status"], "counts": report["counts"], "gate_a": report["gate_a"]}, indent=2))
    return 0


def fetch_recalls(term: str) -> int:
    if not term or len(term) > 80:
        raise ValueError("Product term must be 1–80 characters")
    url = RECALL_API + "?" + urlencode({"format": "json", "ProductName": term})
    base = new_snapshot_dir(ROOT, "cpsc_recalls")
    manifest = fetch_snapshot(url, base, "recalls.json", max_bytes=20_000_000)
    report = {"snapshot_dir": str(base), "status": manifest["status"], "search_term": term,
              "sha256": manifest.get("sha256"), "attempts": manifest["attempts"]}
    if manifest["status"] == "DOWNLOADED":
        records = json.loads((base / "recalls.json").read_text(encoding="utf-8"))
        if not isinstance(records, list):
            raise ValueError("Unexpected CPSC recall API response")
        report["returned_records"] = len(records)
        report["exact_record_urls"] = sum(bool(x.get("URL")) for x in records)
        report["status"] = "EXECUTED"
    out = ROOT / "reports" / "data_audit" / f"recalls_{base.name}.json"
    write_json(out, report)
    print(json.dumps({"report": str(out), "status": report["status"], "returned_records": report.get("returned_records")}, indent=2))
    return 0 if report["status"] == "EXECUTED" else 2


def search_recall_snapshot(snapshot: str, query: str, cutoff: str | None) -> int:
    path = ROOT / "data" / "raw" / "cpsc_recalls" / snapshot / "recalls.json"
    if not path.is_file():
        raise FileNotFoundError(path)
    records = json.loads(path.read_text(encoding="utf-8"))
    result = search_recalls(records, query, cutoff=cutoff)
    result["snapshot"] = snapshot
    print(json.dumps(result, indent=2))
    return 0


def brief_recall_snapshot(snapshot: str, query: str, cutoff: str | None) -> int:
    path = ROOT / "data" / "raw" / "cpsc_recalls" / snapshot / "recalls.json"
    if not path.is_file():
        raise FileNotFoundError(path)
    records = json.loads(path.read_text(encoding="utf-8"))
    retrieval = search_recalls(records, query, cutoff=cutoff, handset_only=True)
    result = evidence_brief(records, retrieval)
    result["snapshot"] = snapshot
    result["retrieval_status"] = retrieval["status"]
    print(json.dumps(result, indent=2))
    return 0


def review_incident(incident_snapshot: str, recall_snapshot: str, report_id: str) -> int:
    incident_path = ROOT / "data" / "raw" / "cpsc" / incident_snapshot / "SPDB.zip"
    recall_path = ROOT / "data" / "raw" / "cpsc_recalls" / recall_snapshot / "recalls.json"
    incident = find_incident(incident_path, report_id)
    if incident is None:
        print(json.dumps({"status": "NOT_FOUND", "report_id": report_id}))
        return 2
    try:
        cutoff = datetime.strptime(incident["publication_date"], "%m/%d/%Y").date().isoformat()
    except (TypeError, ValueError):
        print(json.dumps({"status": "ABSTAIN_NO_VALID_PUBLICATION_DATE", "incident": incident}, indent=2))
        return 2
    records = json.loads(recall_path.read_text(encoding="utf-8"))
    retrieval = search_recalls(records, incident_query(incident), cutoff=cutoff,
                              required_model=incident["model_excerpt"], handset_only=True)
    print(json.dumps({"status": "UNREVIEWED_INCIDENT_WITH_CANDIDATE_EVIDENCE" if retrieval["evidence"] else "ABSTAIN_NO_MATCHED_RECALL_EVIDENCE",
                      "incident": incident, "historical_cutoff": cutoff,
                      "recall_subset": "CPSC ProductName=phone API snapshot; not full recall corpus",
                      "recall_retrieval": retrieval,
                      "warning": "Incident allegations and lexical recall candidates require human product-match and claim-support review."}, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["audit-fcc", "fetch-cpsc", "audit-cpsc", "fetch-recalls", "search-recalls", "evidence-brief", "review-incident"])
    parser.add_argument("--snapshot", help="CPSC snapshot directory name for audit-cpsc")
    parser.add_argument("--term", help="CPSC ProductName search term for fetch-recalls")
    parser.add_argument("--query", help="Evidence search query for search-recalls")
    parser.add_argument("--cutoff", help="YYYY-MM-DD historical evidence cutoff")
    parser.add_argument("--incident-snapshot", help="CPSC incident ZIP snapshot")
    parser.add_argument("--recall-snapshot", help="CPSC recall API snapshot")
    parser.add_argument("--report-id", help="CPSC report identifier")
    args = parser.parse_args()
    if args.command == "audit-fcc":
        return audit_fcc()
    if args.command == "fetch-cpsc":
        return fetch_cpsc()
    if args.command == "fetch-recalls":
        if not args.term:
            parser.error("--term is required for fetch-recalls")
        return fetch_recalls(args.term)
    if args.command == "search-recalls":
        if not args.snapshot or not args.query:
            parser.error("--snapshot and --query are required for search-recalls")
        return search_recall_snapshot(args.snapshot, args.query, args.cutoff)
    if args.command == "evidence-brief":
        if not args.snapshot or not args.query:
            parser.error("--snapshot and --query are required for evidence-brief")
        return brief_recall_snapshot(args.snapshot, args.query, args.cutoff)
    if args.command == "review-incident":
        if not args.incident_snapshot or not args.recall_snapshot or not args.report_id:
            parser.error("--incident-snapshot, --recall-snapshot, and --report-id are required")
        return review_incident(args.incident_snapshot, args.recall_snapshot, args.report_id)
    if not args.snapshot:
        parser.error("--snapshot is required for audit-cpsc")
    return audit_cpsc(args.snapshot)


if __name__ == "__main__":
    sys.exit(main())
