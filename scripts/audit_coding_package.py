"""Check final results, local demo, source identity, and file hashes."""

import argparse
import hashlib
import json
from pathlib import Path

from app.server import evidence_payload, program_payload, status_payload

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    manifest = read("reports/experiments/final_results_manifest_20261114.json")
    table = (ROOT / manifest["outputs"]["table"]["path"]).read_text(encoding="utf-8")
    recall = read("reports/experiments/rag_v2_human_review_evaluation_20261111.json")["summaries"]["recall"]
    programs = read("reports/experiments/manufacturer_v2_human_review_evaluation_20261111.json")
    usefulness = read("reports/experiments/answer_usefulness_result_20261114.json")
    recovery = read("reports/experiments/recovery_fault_matrix_v2_20261114.json")
    demo = read("reports/experiments/local_demo_verification_v5_20261114.json")
    notice = evidence_payload("Galaxy Note7 fire hazard", model="Galaxy Note7")
    pixel = program_payload("Pixel 7a battery swelling", model="Pixel 7a")
    checks = {
        "all_result_input_hashes_match": all(digest(ROOT / item["path"]) == item["sha256"]
                                         for item in manifest["inputs"].values()),
        "table_hash_matches": digest(ROOT / manifest["outputs"]["table"]["path"])
                              == manifest["outputs"]["table"]["sha256"],
        "figure_hashes_and_links_match": all(
            digest(ROOT / item["path"]) == item["sha256"]
            and f"../figures/{Path(item['path']).name}" in table
            for item in manifest["outputs"]["figures"].values()),
        "reviewed_retrieval_counts_match_table": (
            f"| CPSC recall v2 | {recall['n_scored']} | {recall['n_answerable']} |"
            in table and f"| Manufacturer v2 | {programs['n_scored']} | {programs['n_answerable']} |" in table),
        "reviewed_source_field_and_citation_identity": (
            recall["exact_field_claim_support_rate"] == recall["citation_identity_rate"] == 1.0
            and programs["exact_field_claim_support_rate"] == programs["citation_identity_rate"] == 1.0),
        "usefulness_review_limit_disclosed": usefulness["source_bound_preferred"] == 4
            and "paraphrased answer summaries" in table and "Citations were visible" in table,
        "recovery_count_matches_dashboard": len(recovery["runs"]) == 12
            and status_payload()["recovery_result"]["policy_runs"] == 12,
        "official_recall_identity": {x["recall_number"] for x in notice["citations"]}
            == {"16266", "17011"} and all(
                x["official_url"].startswith("https://www.cpsc.gov/") for x in notice["citations"]),
        "official_program_identity": bool(pixel["citations"]) and all(
            x["source_type"] == "MANUFACTURER_SERVICE_PROGRAM"
            and x["official_url"].startswith("https://support.google.com/") for x in pixel["citations"]),
        "local_demo_passed": demo["status"] == "PASS" and len(demo["checks"]) == 14
            and all(demo["checks"].values()),
    }
    result = {"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
              "limitations": "Checks saved results and two live source examples; the small, selected human review sets do not establish general performance."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
