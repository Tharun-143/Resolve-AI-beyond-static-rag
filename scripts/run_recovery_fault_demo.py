"""Run controlled valid and rejected fallback scenarios on a saved recall snapshot."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.fault_harness import run_retrieval_fault

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument("--output", type=Path, help="New output path; existing reports are never replaced")
    args = parser.parse_args()
    if not args.snapshot.isalnum():
        parser.error("Snapshot name must be alphanumeric")
    base = ROOT / "data" / "raw" / "cpsc_recalls" / args.snapshot
    path = base / "recalls.json"
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != manifest["sha256"]:
        raise ValueError("Recall snapshot hash mismatch")
    records = json.loads(path.read_text(encoding="utf-8"))
    result = {"status": "CONTROLLED_FAULT_RUN", "snapshot_sha256": digest,
              "valid_fallback": run_retrieval_fault(records, args.query, fallback_valid=True),
              "rejected_fallback": run_retrieval_fault(records, args.query, fallback_valid=False)}
    output = args.output or ROOT / "reports" / "experiments" / f"recovery_fault_{args.snapshot}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"output": str(output), "valid_status": result["valid_fallback"]["status"],
                      "rejected_status": result["rejected_fallback"]["status"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
