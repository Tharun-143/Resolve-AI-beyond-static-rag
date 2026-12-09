"""Score the frozen system-name-hidden answer-usefulness preferences."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {"A", "B", "TIE", "UNSURE"}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--answers", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text(encoding="utf-8"))
    if protocol.get("status") != "FROZEN_BEFORE_HUMAN_REVIEW":
        raise ValueError("Protocol not frozen")
    for name, expected in protocol["file_sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError(f"Review artifact changed: {name}")
    queue = json.loads((ROOT / "reports/experiments/answer_usefulness_review_queue_v2_20261114.json")
                       .read_text(encoding="utf-8"))
    key = json.loads((ROOT / "reports/experiments/answer_usefulness_review_key_v2_20261114.json")
                     .read_text(encoding="utf-8"))
    answers = json.loads(args.answers.read_text(encoding="utf-8"))
    if (answers.get("status") != "USER_REVIEWED" or not answers.get("reviewer")
            or answers.get("queue_sha256") != digest(ROOT / "reports/experiments/answer_usefulness_review_queue_v2_20261114.json")
            or set(answers["answers"]) != {case["id"] for case in queue["cases"]}):
        raise ValueError("Human review incomplete or mismatched")
    rows = []
    for case in queue["cases"]:
        choice = answers["answers"][case["id"]]
        if choice not in ALLOWED:
            raise ValueError(f"Invalid answer for {case['id']}")
        rows.append({"id": case["id"], "choice": choice,
                     "preferred_system": key["mapping"][case["id"]][choice] if choice in {"A", "B"} else choice})
    counts = Counter(row["preferred_system"] for row in rows)
    result = {"status": "SYSTEM_NAME_HIDDEN_USEFULNESS_REVIEW",
              "n_cases": len(rows), "source_bound_preferred": counts["source_bound"],
              "no_retrieval_preferred": counts["no_retrieval"],
              "ties": counts["TIE"], "unsure": counts["UNSURE"],
              "rows": rows,
              "provenance": {"protocol_sha256": digest(args.protocol),
                             "answers_sha256": digest(args.answers), "reviewer": answers["reviewer"]},
              "limitation": "Four selected familiar questions; system names hidden but citations visible; one reviewer. No general usefulness estimate or statistical significance claim."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in result.items() if key != "rows"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
