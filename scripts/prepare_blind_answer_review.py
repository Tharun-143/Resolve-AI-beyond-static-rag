"""Prepare a source-bound, system-name-hidden usefulness review."""

import argparse
import hashlib
import json
import random
import re
from pathlib import Path

from resolve_ai.manufacturer_evidence_v2 import answer_from_manufacturer_programs_v2
from resolve_ai.rag_v2 import answer_from_recalls_v2

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ("U01", "recall", "Does CPSC have a fire-hazard notice for the Samsung Galaxy Note7?", "Galaxy Note7"),
    ("U02", "recall", "Which notice covers a Galaxy Note7 received as a replacement after the earlier recall?", "Galaxy Note7"),
    ("U03", "manufacturer", "Is there a Google repair program for unexpected Pixel 7a battery swelling?", "Pixel 7a"),
    ("U04", "manufacturer", "Does the Pixel 7a battery page offer a rear camera repair program?", "Pixel 7a"),
]
BASELINE = ("I cannot check a saved official notice or manufacturer page for this question. "
            "Please check the official source before deciding whether a program applies.")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render_evidence(result: dict, lane: str, question: str) -> str:
    if not result["citations"]:
        return result["answer"] + " " + result["scope_note"]
    lines = [result["answer"]]
    for citation in result["citations"][:2]:
        if lane == "recall":
            description_sentences = re.split(r"(?<=\.)\s+", citation["description_excerpt"])
            if "replacement" in question.casefold():
                excerpt = next((sentence for sentence in description_sentences
                                if "replacement" in sentence.casefold()), citation["description_excerpt"])
            else:
                excerpt = citation["hazard_excerpts"][0] if citation["hazard_excerpts"] else citation["description_excerpt"]
            lines.append(f"Recall {citation['recall_number']}: {excerpt} Source: {citation['official_url']}")
        else:
            excerpt = citation["exact_excerpt"].split(".", 1)[0] + "."
            lines.append(f"{citation['publisher']} page: {excerpt} Source: {citation['official_url']}")
    lines.append(result["scope_note"])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recalls", required=True, type=Path)
    parser.add_argument("--programs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--key", required=True, type=Path)
    args = parser.parse_args()
    recalls = json.loads(args.recalls.read_text(encoding="utf-8"))
    programs = json.loads(args.programs.read_text(encoding="utf-8"))
    rng = random.Random(20261114)
    queue = {"status": "AWAITING_BLIND_TO_SYSTEM_NAME_HUMAN_USEFULNESS_REVIEW",
             "instruction": "For each question, choose A, B, TIE, or UNSURE for the more useful answer that stays supported by the linked source. A safe abstention can be best for an unsupported issue. System names are hidden, but citation presence is visible.",
             "cases": [],
             "source_sha256": {"recalls": digest(args.recalls), "programs": digest(args.programs)},
             "limitation": "Four selected questions, one reviewer, prior familiarity with these questions; this is a small usefulness check, not a general blind trial."}
    key = {"status": "FROZEN_BEFORE_REVIEW", "seed": 20261114, "mapping": {}}
    for case_id, lane, question, model in CASES:
        result = (answer_from_recalls_v2(recalls, question, model=model) if lane == "recall"
                  else answer_from_manufacturer_programs_v2(programs, question, model=model))
        options = [("no_retrieval", BASELINE), ("source_bound", render_evidence(result, lane, question))]
        rng.shuffle(options)
        queue["cases"].append({"id": case_id, "question": question,
                               "A": options[0][1], "B": options[1][1]})
        key["mapping"][case_id] = {"A": options[0][0], "B": options[1][0]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(queue, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    key["queue_sha256"] = digest(args.output)
    args.key.parent.mkdir(parents=True, exist_ok=True)
    with args.key.open("x", encoding="utf-8") as stream:
        json.dump(key, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"queue_sha256": digest(args.output), "cases": len(queue["cases"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
