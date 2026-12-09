"""Run a small reproducible HTTP demo across all local prototype components."""

import argparse
import hashlib
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.server import Handler

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"

    def get(path: str) -> dict:
        with urlopen(base + path, timeout=10) as response:
            if response.status != 200:
                raise ValueError(f"HTTP failure for {path}")
            return json.load(response)

    def get_text(path: str) -> str:
        with urlopen(base + path, timeout=10) as response:
            if response.status != 200:
                raise ValueError(f"HTTP failure for {path}")
            return response.read().decode("utf-8")

    try:
        status = get("/api/status")
        recall = get("/api/evidence?" + urlencode({"q": "Galaxy Note7 fire hazard",
                                                    "model": "Galaxy Note7"}))
        unsupported_recall = get("/api/evidence?" + urlencode({"q": "Galaxy Note8 fire hazard",
                                                                "model": "Galaxy Note8"}))
        program = get("/api/program?" + urlencode({"q": "Pixel 7a battery swelling",
                                                    "model": "Pixel 7a"}))
        unsupported_program = get("/api/program?" + urlencode({"q": "Pixel 7a rear camera repair",
                                                                "model": "Pixel 7a"}))
        drift = get("/api/drift")
        recovery = get("/api/recovery")
        monitor = get("/api/monitor")
        page = get_text("/")
        script = get_text("/static/lab.js")
        stylesheet = get_text("/static/lab.css")
        results = get_text("/results")
        body = json.dumps({"description": "Samsung Galaxy Note7 smartphone battery overheated"}).encode("utf-8")
        request = Request(base + "/api/classify", data=body,
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=10) as response:
            classification = json.load(response)
        checks = {
            "reviewed_classifier_score_displayed": status["classifier_result"]["accuracy"] == 0.8,
            "classifier_inference": classification["label"] == "smartphone",
            "classifier_explanation_terms": bool(classification["top_contributing_terms"]),
            "official_recall_cited": {item["recall_number"] for item in recall["citations"]} == {"16266", "17011"},
            "unsupported_recall_abstains": not unsupported_recall["citations"],
            "manufacturer_program_cited": bool(program["citations"]) and all(
                item["source_type"] == "MANUFACTURER_SERVICE_PROGRAM" for item in program["citations"]),
            "unsupported_program_abstains": not unsupported_program["citations"],
            "drift_monitor_loaded": drift["status"] == "CHRONOLOGICAL_INPUT_MIX_MONITOR",
            "monitor_playback_loaded": monitor["status"] == "CONTROLLED_MONITOR_POLICY_COMPARISON",
            "recovery_matrix_loaded": recovery["status"] == "CONTROLLED_RECOVERY_FAULT_MATRIX_V2"
                                      and len(recovery["runs"]) == 12,
            "human_review_loaded": status["rag_quality_result"]["recall_questions"] == 5
                                   and status["rag_quality_result"]["manufacturer_questions"] == 6,
            "viva_page_loaded": "RESOLVE AI · Investigation Lab" in page
                                and "Put a report under the lens" in page
                                and 'data-view-target="recovery-lab"' in page,
            "viva_assets_loaded": "renderInvestigation" in script
                                  and "showProgress" in script
                                  and "waitAtLeast" in script
                                  and ".sidebar" in stylesheet,
            "source_linked_results_loaded": "Coding results summary" in results,
        }
    finally:
        server.shutdown()
        server.server_close()
    result = {"status": "PASS" if all(checks.values()) else "FAIL",
              "checks": checks,
              "provenance": {
                  "classifier_artifact_sha256": digest(ROOT / "models/eligibility_tfidf_centroid_20261111.json"),
                  "recall_source_sha256": digest(ROOT / "data/raw/cpsc_recalls/20261026T174241Z/recalls.json"),
                  "manufacturer_index_sha256": digest(ROOT / "data/curated/manufacturer_programs_v3_20261111.json"),
                  "drift_report_sha256": digest(ROOT / "reports/experiments/candidate_mix_calibrated_20261111.json"),
                  "recovery_report_sha256": digest(ROOT / "reports/experiments/recovery_fault_matrix_v2_20261114.json")},
              "limitation": "Local reproducibility demo only; selected reviewed data and cached sources. No live safety determination."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
