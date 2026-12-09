"""Write a hash-linked descriptive yearly replay from the CPSC candidate index."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.drift_replay import replay_candidate_mix

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--reference-end-year", type=int, required=True)
    parser.add_argument("--min-window-records", type=int, default=20)
    parser.add_argument("--output", type=Path, help="New output path; existing reports are never replaced")
    args = parser.parse_args()
    if not args.snapshot.isalnum():
        parser.error("Snapshot name must be alphanumeric")
    curated = ROOT / "data" / "curated" / args.snapshot
    index = curated / "candidate_index.jsonl"
    manifest = json.loads((curated / "manifest.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(index.read_bytes()).hexdigest()
    if digest != manifest["candidate_index_sha256"]:
        raise ValueError("Candidate index hash mismatch")
    rows = [json.loads(line) for line in index.read_text(encoding="utf-8").splitlines()]
    if len(rows) != manifest["candidate_records"]:
        raise ValueError("Candidate row count mismatch")
    result = replay_candidate_mix(rows, args.reference_end_year, args.min_window_records)
    result["candidate_index_sha256"] = digest
    output = args.output or ROOT / "reports" / "experiments" / f"candidate_mix_{args.snapshot}_ref{args.reference_end_year}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "windows"}, indent=2))
    print(f"Saved {len(result['windows'])} annual windows to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
