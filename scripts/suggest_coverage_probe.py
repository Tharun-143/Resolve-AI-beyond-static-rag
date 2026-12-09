"""Write privacy-minimized weak suggestions for an outside-screen CPSC probe."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

from resolve_ai.weak_labels import suggest_eligibility


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--queue-manifest", type=Path, required=True)
    parser.add_argument("--source-zip", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--candidate-index", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    queue_manifest = json.loads(args.queue_manifest.read_text(encoding="utf-8"))
    source_manifest = json.loads(args.source_manifest.read_text(encoding="utf-8"))
    queue_hash, source_hash = sha256(args.queue), sha256(args.source_zip)
    if queue_hash != queue_manifest["queue_sha256"] or source_hash != source_manifest["sha256"]:
        raise ValueError("Queue or official source hash mismatch")
    if source_hash != queue_manifest["source_sha256"]:
        raise ValueError("Probe queue does not belong to this source snapshot")
    with args.queue.open(encoding="utf-8", newline="") as stream:
        queue = list(csv.DictReader(stream))
    ids = {row["report_id"].strip() for row in queue}
    if not queue or len(ids) != len(queue) or not all(ids):
        raise ValueError("Probe queue has missing or duplicate IDs")
    candidate_ids = {json.loads(line)["source_record_id"] for line in
                     args.candidate_index.read_text(encoding="utf-8").splitlines()}
    if ids & candidate_ids:
        raise ValueError("Probe overlaps the candidate screen")

    suggestions = {}
    with zipfile.ZipFile(args.source_zip) as zf, zf.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        first = next(reader)
        header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
        for values in reader:
            if len(values) != len(header):
                raise ValueError("Malformed source row")
            row = dict(zip(header, values))
            report_id = (row.get("Report No.") or "").strip()
            if report_id in ids:
                if report_id in suggestions:
                    raise ValueError(f"Duplicate source ID: {report_id}")
                label, rule_ids = suggest_eligibility(row)
                suggestions[report_id] = {"report_id": report_id,
                                          "weak_eligibility": label,
                                          "eligibility_rule_ids": rule_ids,
                                          "label_origin": "LOCAL_RULE_SUGGESTION_V6",
                                          "verification_status": "UNVERIFIED_WEAK_LABEL"}
    if set(suggestions) != ids:
        raise ValueError("Some probe IDs were not found in the official source")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with args.output.open("xb") as stream:
        for report_id in sorted(suggestions):
            line = (json.dumps(suggestions[report_id], sort_keys=True) + "\n").encode("utf-8")
            stream.write(line)
            digest.update(line)
    manifest = {"status": "UNVERIFIED_OUTSIDE_SCREEN_SUGGESTIONS",
                "source_sha256": source_hash, "queue_sha256": queue_hash,
                "candidate_index_sha256": sha256(args.candidate_index),
                "suggestions_sha256": digest.hexdigest(), "records": len(suggestions),
                "eligibility_counts": dict(Counter(r["weak_eligibility"] for r in suggestions.values())),
                "privacy_note": "No source narrative, model, or product description is persisted in suggestions.",
                "use_limit": "Rule suggestions only; not independent coverage validation or screen recall."}
    manifest_path = args.output.with_name(args.output.stem + "_manifest.json")
    with manifest_path.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
