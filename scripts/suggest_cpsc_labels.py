"""Write immutable, privacy-minimized weak-label suggestions for CPSC candidates."""

import argparse
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

from resolve_ai.weak_labels import suggest_record

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    args = parser.parse_args()
    if not args.snapshot.isalnum():
        parser.error("Snapshot name must be alphanumeric")
    source = ROOT / "data" / "raw" / "cpsc" / args.snapshot
    curated = ROOT / "data" / "curated" / args.snapshot
    zip_path = source / "SPDB.zip"
    source_manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    candidate_manifest = json.loads((curated / "manifest.json").read_text(encoding="utf-8"))
    candidate_index = curated / "candidate_index.jsonl"
    if sha256(zip_path) != source_manifest["sha256"] or source_manifest["sha256"] != candidate_manifest["source_sha256"]:
        raise ValueError("Official source snapshot hash mismatch")
    if sha256(candidate_index) != candidate_manifest["candidate_index_sha256"]:
        raise ValueError("Candidate index hash mismatch")
    ids = {json.loads(line)["source_record_id"] for line in candidate_index.read_text(encoding="utf-8").splitlines()}
    if len(ids) != candidate_manifest["candidate_records"]:
        raise ValueError("Candidate IDs are not unique")
    suggestions = []
    with zipfile.ZipFile(zip_path) as zf, zf.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        first = next(reader)
        header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
        for values in reader:
            if len(values) != len(header):
                raise ValueError("Malformed source row")
            row = dict(zip(header, values))
            if (row.get("Report No.") or "").strip() in ids:
                suggestions.append(suggest_record(row))
    if len(suggestions) != len(ids) or {r["source_record_id"] for r in suggestions} != ids:
        raise ValueError("Suggestion coverage mismatch")
    suggestions.sort(key=lambda r: r["source_record_id"])
    output = curated / "weak_labels_v6.jsonl"
    digest = hashlib.sha256()
    with output.open("xb") as stream:
        for row in suggestions:
            line = (json.dumps(row, sort_keys=True) + "\n").encode("utf-8")
            digest.update(line)
            stream.write(line)
    counts = Counter(row["weak_eligibility"] for row in suggestions)
    hazard_counts = Counter(row["weak_hazard_label"] or "UNRESOLVED" for row in suggestions if row["weak_eligibility"] == "yes")
    report = {"status": "UNVERIFIED_WEAK_LABELS", "source_snapshot": args.snapshot,
              "source_sha256": source_manifest["sha256"],
              "candidate_index_sha256": candidate_manifest["candidate_index_sha256"],
              "weak_labels_sha256": digest.hexdigest(), "records": len(suggestions),
              "eligibility_counts": dict(counts), "hazard_counts_among_weak_yes": dict(hazard_counts),
              "method": "Conservative deterministic local keyword rules; no human adjudication",
              "privacy_note": "No incident narrative, model identifier, or product description is persisted in the weak-label file.",
              "use_limit": "Exploratory development only. Not independent reference labels, final training truth, or measured classifier accuracy."}
    (curated / "weak_labels_v6_manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
