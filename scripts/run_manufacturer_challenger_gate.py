"""Exploratory quality gate for manufacturer evidence version promotion."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.manufacturer_evidence import answer_from_manufacturer_programs
from resolve_ai.manufacturer_evidence_v2 import answer_from_manufacturer_programs_v2

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score(answerer, documents: list[dict], cases: list[dict], labels: dict[str, str]) -> dict:
    positive = negative = hit = abstained = false_citations = 0
    for case in cases:
        expected = labels[case["id"]]
        if expected == "UNSURE":
            continue
        result = answerer(documents, case["query"], model=case["model"])
        returned = {citation["source_id"] for citation in result["citations"]}
        if expected == "NONE":
            negative += 1
            abstained += not returned
            false_citations += bool(returned)
        else:
            positive += 1
            hit += expected in returned
    return {"n_answerable": positive, "n_unanswerable": negative,
            "recall_at_3": hit / positive if positive else None,
            "unanswerable_abstention_rate": abstained / negative if negative else None,
            "false_citation_count": false_citations}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", required=True, type=Path)
    parser.add_argument("--answers", required=True, type=Path)
    parser.add_argument("--programs", required=True, type=Path)
    parser.add_argument("--programs-manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--registry", required=True, type=Path)
    args = parser.parse_args()
    queue = json.loads(args.queue.read_text(encoding="utf-8"))
    answers = json.loads(args.answers.read_text(encoding="utf-8"))
    manifest = json.loads(args.programs_manifest.read_text(encoding="utf-8"))
    if (answers.get("status") != "USER_REVIEWED"
            or answers.get("queue_sha256") != digest(args.queue)
            or manifest["index_sha256"] != digest(args.programs)):
        raise ValueError("Review or source provenance mismatch")
    documents = json.loads(args.programs.read_text(encoding="utf-8"))
    active = score(answer_from_manufacturer_programs, documents, queue["cases"], answers["answers"])
    challenger = score(answer_from_manufacturer_programs_v2, documents, queue["cases"], answers["answers"])
    passed = (challenger["recall_at_3"] is not None
              and challenger["recall_at_3"] >= active["recall_at_3"]
              and challenger["unanswerable_abstention_rate"] >= active["unanswerable_abstention_rate"]
              and challenger["false_citation_count"] == 0
              and challenger["false_citation_count"] < active["false_citation_count"])
    old_code = "resolve_ai/manufacturer_evidence.py"
    new_code = "resolve_ai/manufacturer_evidence_v2.py"
    report = {"status": "EXPLORATORY_CHALLENGER_GATE_PASS" if passed else "EXPLORATORY_CHALLENGER_GATE_FAIL",
              "active_before": "manufacturer_v1", "challenger": "manufacturer_v2",
              "predefined_for_this_run": False,
              "gate": "Challenger recall no lower; abstention no lower; zero false citations; fewer false citations than active",
              "active_metrics": active, "challenger_metrics": challenger,
              "source_index_sha256": digest(args.programs),
              "queue_sha256": digest(args.queue), "answers_sha256": digest(args.answers),
              "code_sha256": {old_code: digest(ROOT / old_code), new_code: digest(ROOT / new_code)},
              "limitation": "Gate was specified after labels and is exploratory. Six selected cases, one reviewer. No broad promotion safety claim."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    registry = {"status": "LOCAL_EVIDENCE_VERSION_REGISTRY",
                "active_version": "manufacturer_v2" if passed else "manufacturer_v1",
                "versions": {"manufacturer_v1": {"code_path": old_code, "code_sha256": report["code_sha256"][old_code]},
                             "manufacturer_v2": {"code_path": new_code, "code_sha256": report["code_sha256"][new_code]}},
                "source_index_sha256": report["source_index_sha256"],
                "gate_report_sha256": digest(args.output),
                "note": "Exploratory local registry. Human-reviewed small set; no automatic deployment or production claim."}
    args.registry.parent.mkdir(parents=True, exist_ok=True)
    with args.registry.open("x", encoding="utf-8") as stream:
        json.dump(registry, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"status": report["status"], "active": active,
                      "challenger": challenger, "registry_active": registry["active_version"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
