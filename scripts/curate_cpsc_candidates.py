"""Write a hashed, immutable, unlabeled CPSC candidate index."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.curation import curate_cpsc_candidates

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    args = parser.parse_args()
    if not args.snapshot.isalnum():
        parser.error("snapshot must be an alphanumeric directory name")
    source = ROOT / "data" / "raw" / "cpsc" / args.snapshot
    raw = source / "SPDB.zip"
    source_manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    if hashlib.sha256(raw.read_bytes()).hexdigest() != source_manifest["sha256"]:
        raise ValueError("Source snapshot hash mismatch")
    records, report = curate_cpsc_candidates(raw, args.snapshot)
    output = ROOT / "data" / "curated" / args.snapshot
    output.mkdir(parents=True, exist_ok=False)
    path = output / "candidate_index.jsonl"
    digest = hashlib.sha256()
    with path.open("xb") as stream:
        for row in records:
            line = (json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
            digest.update(line)
            stream.write(line)
    report["source_sha256"] = source_manifest["sha256"]
    report["candidate_index_sha256"] = digest.hexdigest()
    report["candidate_index_path"] = str(path)
    (output / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"manifest": str(output / "manifest.json"), "candidate_records": len(records),
                      "grouping": report["grouping"], "status": report["status"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
