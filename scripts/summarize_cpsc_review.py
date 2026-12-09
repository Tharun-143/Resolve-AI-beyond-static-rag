"""Validate a completed eligibility queue and summarize each sampling stratum."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


def summarize(path: Path) -> dict:
    groups = defaultdict(Counter)
    errors = []
    seen = set()
    with path.open(encoding="utf-8", newline="") as stream:
        for line, row in enumerate(csv.DictReader(stream), start=2):
            rid = row.get("report_id", "").strip()
            if not rid or rid in seen:
                errors.append(f"line {line}: missing or duplicate report_id")
            seen.add(rid)
            label = row.get("human_eligible", "").strip().lower()
            reason = row.get("exclusion_reason", "").strip()
            reviewer = row.get("reviewer", "").strip()
            if label not in {"yes", "no", "uncertain"}:
                errors.append(f"line {line}: eligibility must be yes, no, or uncertain")
            if label == "no" and reason not in {"accessory", "toy", "unrelated_product", "context_mention", "other"}:
                errors.append(f"line {line}: invalid exclusion reason")
            if label == "uncertain" and not reason:
                errors.append(f"line {line}: uncertain case needs a short reason")
            if not reviewer:
                errors.append(f"line {line}: missing reviewer")
            groups[row.get("stratum", "UNKNOWN")][label] += 1
    return {"status": "VALIDATED_ANNOTATIONS" if not errors else "INCOMPLETE_OR_INVALID",
            "rows": len(seen), "by_stratum": {k: dict(v) for k, v in sorted(groups.items())},
            "errors": errors, "note": "Counts are from a stratified sample and are not full-corpus eligibility counts."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("queue", type=Path)
    args = parser.parse_args()
    result = summarize(args.queue)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "VALIDATED_ANNOTATIONS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
