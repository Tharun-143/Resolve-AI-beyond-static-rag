"""Compare hashed official recall API snapshots for smartphone evidence coverage."""

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from resolve_ai.retrieval import handset_notice_candidate, official_record_url, title_url_consistent


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="append", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    by_id = defaultdict(list)
    snapshots = []
    for folder in args.snapshot:
        manifest_path, data_path = folder / "manifest.json", folder / "recalls.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if sha256(data_path) != manifest["sha256"]:
            raise ValueError(f"Snapshot hash mismatch: {folder}")
        records = json.loads(data_path.read_text(encoding="utf-8"))
        snapshots.append({"term": manifest.get("term") or manifest["url"].split("ProductName=")[-1],
                          "record_count": len(records), "sha256": manifest["sha256"]})
        for row in records:
            by_id[str(row["RecallNumber"])].append(row)
    clear = []
    for rid, versions in sorted(by_id.items()):
        row = versions[0]
        if (handset_notice_candidate(row) and official_record_url(row.get("URL") or "")
                and title_url_consistent(row.get("Title") or "", row.get("URL") or "")):
            clear.append({"recall_number": rid, "title": row["Title"],
                          "official_url": row["URL"], "query_occurrences": len(versions)})
    report = {"status": "AUDITED_SCREEN_NOT_EXHAUSTIVE", "snapshots": snapshots,
              "unique_recall_ids": len(by_id), "clear_handset_notice_count": len(clear),
              "clear_handset_notices": clear,
              "scope_note": "Conservative title-based smartphone screen. Other records may require manual review; API product-name searches do not establish complete recall coverage."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
