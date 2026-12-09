"""Check citation and abstention invariants on a hashed official recall snapshot."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.rag import answer_from_recalls


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recalls", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if sha256(args.recalls) != manifest["sha256"]:
        raise ValueError("Official recall snapshot hash mismatch")
    records = json.loads(args.recalls.read_text(encoding="utf-8"))
    cases = json.loads(args.cases.read_text(encoding="utf-8"))["cases"]
    by_id = {str(record["RecallNumber"]): record for record in records}
    outcomes = []
    for case in cases:
        result = answer_from_recalls(records, case["query"], model=case.get("model"),
                                     cutoff=case.get("cutoff"))
        found = {citation["recall_number"] for citation in result["citations"]}
        expected = set(case["expected_recall_ids"])
        exact_claims = True
        for claim in result["claims"]:
            source = by_id[claim["recall_number"]]
            if claim["source_field"] in {"Title", "Description"}:
                exact_claims &= claim["text"] == source.get(claim["source_field"], "").strip()
            elif claim["source_field"] == "Hazards.Name":
                exact_claims &= claim["text"] in [hazard.get("Name", "").strip()
                                                  for hazard in source.get("Hazards", [])]
            else:
                exact_claims = False
        passed = (result["status"] == case["expected_status"] and
                  found == expected and exact_claims and
                  (not result["claims"] or bool(result["citations"])))
        outcomes.append({"id": case["id"], "pass": passed,
                         "status": result["status"], "returned_recall_ids": sorted(found),
                         "exact_source_field_claims": exact_claims})
    report = {
        "status": "PASS" if all(item["pass"] for item in outcomes) else "FAIL",
        "cases": outcomes,
        "case_count": len(outcomes),
        "source_sha256": sha256(args.recalls),
        "case_set_sha256": sha256(args.cases),
        "limitation": "Source-derived smoke cases check implementation behavior; they are not an independent relevance or answer-quality evaluation.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
