"""Local investigation lab for audited research artifacts."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from resolve_ai.rag_v2 import answer_from_recalls_v2
from resolve_ai.manufacturer_evidence_v2 import answer_from_manufacturer_programs_v2
from resolve_ai.classifier_inference import classify_text

ROOT = Path(__file__).resolve().parents[1]
TITLE = "Enhancing RAG Through Knowledge Drift Detection and Machine Learning-Based Adaptive Recovery"
AUDIT = ROOT / "reports" / "data_audit" / "milestone2_20261026T173834Z_v3.json"
WEAK = ROOT / "data" / "curated" / "20261026T173834Z" / "weak_labels_v6_manifest.json"
RECALLS = ROOT / "data" / "raw" / "cpsc_recalls" / "20261026T174241Z" / "recalls.json"
RECALLS_MANIFEST = ROOT / "data" / "raw" / "cpsc_recalls" / "20261026T174241Z" / "manifest.json"
REPLAY = ROOT / "reports" / "experiments" / "candidate_mix_20261026T173834Z_ref2015.json"
DRIFT_CAL = ROOT / "reports" / "experiments" / "candidate_mix_calibrated_20261111.json"
FAULT = ROOT / "reports" / "experiments" / "recovery_fault_20261026T174241Z.json"
RECOVERY_MATRIX = ROOT / "reports" / "experiments" / "recovery_fault_matrix_v2_20261114.json"
CLASSIFIER = ROOT / "reports" / "experiments" / "eligibility_final_test_audit_20261111.json"
RAG_SMOKE = ROOT / "reports" / "experiments" / "rag_source_smoke_result_v2_20261111.json"
RAG_EVAL = ROOT / "reports" / "experiments" / "rag_v2_human_review_evaluation_20261111.json"
PROGRAM_EVAL = ROOT / "reports" / "experiments" / "manufacturer_v2_human_review_evaluation_20261111.json"
PROGRAMS = ROOT / "data" / "curated" / "manufacturer_programs_v3_20261111.json"
PROGRAMS_MANIFEST = ROOT / "data" / "curated" / "manufacturer_programs_v3_20261111_manifest.json"
MODEL = ROOT / "models" / "eligibility_tfidf_centroid_20261111.json"
MODEL_MANIFEST = ROOT / "models" / "eligibility_tfidf_centroid_20261111_manifest.json"
EVIDENCE_REGISTRY = ROOT / "models" / "evidence_version_registry_20261111.json"
CHALLENGER_GATE = ROOT / "reports" / "experiments" / "manufacturer_challenger_gate_20261111.json"
MONITOR_COMPARISON = ROOT / "reports" / "experiments" / "monitor_policy_comparison_20261111.json"
STATIC = ROOT / "app" / "static"


def read_json(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def status_payload() -> dict:
    audit, weak, replay, fault = (read_json(path) for path in (AUDIT, WEAK, REPLAY, FAULT))
    classifier, rag_smoke = (read_json(path) for path in (CLASSIFIER, RAG_SMOKE))
    rag_eval, program_eval, drift_cal, recovery_matrix = (
        read_json(path) for path in (RAG_EVAL, PROGRAM_EVAL, DRIFT_CAL, RECOVERY_MATRIX))
    return {"title": TITLE, "scope": "Smartphone handsets only",
            "snapshot_date": "2026-10-26", "incident_rows": audit["cpsc"]["incident_rows"],
            "recall_rows_in_bulk_export": audit["cpsc"]["recall_rows"],
            "screened_candidates": weak["records"],
            "weak_eligibility_counts": weak["eligibility_counts"],
            "weak_label_status": weak["status"],
            "reference_labels": "116 reviewed cases; one human reviewer with AI source QA",
            "classifier_result": {"selected_model": classifier["selected_model"],
                                  "test_n": classifier["final_test_n"],
                                  "macro_f1": classifier["selected_final_test_macro_f1"],
                                  "accuracy": classifier["selected_final_test_accuracy"],
                                  "population_accuracy": "NOT_ESTABLISHED"},
            "rag_quality_result": {
                "recall_questions": rag_eval["summaries"]["recall"]["n_scored"],
                "recall_at_3": rag_eval["summaries"]["recall"]["mean_recall_at_3"],
                "recall_correct_abstentions": rag_eval["summaries"]["recall"]["unanswerable_abstention_rate"],
                "manufacturer_questions": program_eval["n_scored"],
                "manufacturer_recall_at_3": program_eval["mean_recall_at_3"],
                "manufacturer_correct_abstentions": program_eval["unanswerable_abstention_rate"],
                "general_quality": "NOT_ESTABLISHED"},
            "rag_source_smoke_status": rag_smoke["status"],
            "drift_result": {"scope": "SCREENED_CANDIDATE_MIX_ONLY",
                             "threshold_js_bits": drift_cal["threshold_js_bits"],
                             "evaluation_windows": drift_cal["evaluation_windows"],
                             "accuracy_loss": "NOT_MEASURED"},
            "replay_windows": len(replay["windows"]),
            "recovery_result": {"scope": "CONTROLLED_LOCAL_FAULT_ONLY",
                                "policy_runs": len(recovery_matrix["runs"])},
            "valid_fallback_status": fault["valid_fallback"]["status"],
            "rejected_fallback_status": fault["rejected_fallback"]["status"]}


def evidence_payload(query: str, cutoff: str | None = None,
                     model: str | None = None) -> dict:
    if not query or len(query) > 120:
        raise ValueError("Query must contain 1–120 characters")
    if model is not None and len(model) > 80:
        raise ValueError("Model must contain at most 80 characters")
    raw = RECALLS.read_bytes()
    if hashlib.sha256(raw).hexdigest() != read_json(RECALLS_MANIFEST)["sha256"]:
        raise ValueError("Recall source snapshot hash mismatch")
    records = json.loads(raw)
    brief = answer_from_recalls_v2(records, query, model=model, cutoff=cutoff)
    brief["snapshot_date"] = "2026-10-26"
    brief["subset_limit"] = "Saved CPSC ProductName=phone API response; not a complete smartphone recall corpus"
    return brief


def program_payload(query: str, model: str, cutoff: str | None = None) -> dict:
    if not query or len(query) > 120 or len(model) > 80:
        raise ValueError("Query must contain 1–120 characters and model at most 80")
    raw = PROGRAMS.read_bytes()
    if hashlib.sha256(raw).hexdigest() != read_json(PROGRAMS_MANIFEST)["index_sha256"]:
        raise ValueError("Manufacturer program index hash mismatch")
    registry = read_json(EVIDENCE_REGISTRY)
    version = registry["active_version"]
    if (version != "manufacturer_v2" or registry["source_index_sha256"] != hashlib.sha256(raw).hexdigest()
            or registry["gate_report_sha256"] != hashlib.sha256(CHALLENGER_GATE.read_bytes()).hexdigest()
            or registry["versions"][version]["code_sha256"] != hashlib.sha256(
                (ROOT / registry["versions"][version]["code_path"]).read_bytes()).hexdigest()):
        raise ValueError("Active evidence version registry mismatch")
    result = answer_from_manufacturer_programs_v2(json.loads(raw), query,
                                               model=model, cutoff=cutoff)
    result["source_limit"] = "Four saved official manufacturer service pages; not CPSC recalls"
    return result


def classify_payload(description: str) -> dict:
    if not isinstance(description, str):
        raise ValueError("Description must be text")
    expected = read_json(MODEL_MANIFEST)["sha256"]
    return classify_text(description, MODEL, expected)


def render_html(status: dict, query: str = "", cutoff: str = "",
                model: str = "", evidence: dict | None = None, program_query: str = "",
                program_model: str = "", program_evidence: dict | None = None) -> str:
    """Render the investigation lab shell; data is fetched from local JSON endpoints."""
    template = (STATIC / "index.html").read_text(encoding="utf-8")
    return (template.replace("__PAGE_TITLE__", html.escape(status["title"]))
            .replace("__INITIAL_QUERY__", html.escape(query, quote=True)))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        # Default access logs include the full query string, which may contain report text.
        return

    def respond(self, code: int, body: str, content_type: str) -> None:
        payload = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query, keep_blank_values=True)
        try:
            if parsed.path == "/api/status":
                self.respond(200, json.dumps(status_payload()), "application/json")
            elif parsed.path == "/api/evidence":
                self.respond(200, json.dumps(evidence_payload(params.get("q", [""])[0], params.get("cutoff", [""])[0] or None, params.get("model", [""])[0] or None)), "application/json")
            elif parsed.path == "/api/program":
                self.respond(200, json.dumps(program_payload(params.get("q", [""])[0],
                                                           params.get("model", [""])[0],
                                                           params.get("cutoff", [""])[0] or None)), "application/json")
            elif parsed.path == "/api/replay":
                self.respond(200, json.dumps(read_json(REPLAY)), "application/json")
            elif parsed.path == "/api/drift":
                self.respond(200, json.dumps(read_json(DRIFT_CAL)), "application/json")
            elif parsed.path == "/api/monitor":
                self.respond(200, json.dumps(read_json(MONITOR_COMPARISON)), "application/json")
            elif parsed.path == "/api/recovery":
                self.respond(200, json.dumps(read_json(RECOVERY_MATRIX)), "application/json")
            elif parsed.path == "/static/lab.css":
                self.respond(200, (STATIC / "lab.css").read_text(encoding="utf-8"), "text/css")
            elif parsed.path == "/static/lab.js":
                self.respond(200, (STATIC / "lab.js").read_text(encoding="utf-8"), "text/javascript")
            elif parsed.path == "/results":
                self.respond(200, (ROOT / "reports" / "experiments" / "final_results_20261114.md").read_text(encoding="utf-8"), "text/plain")
            elif parsed.path == "/":
                query = params.get("q", [""])[0]
                cutoff = params.get("cutoff", [""])[0]
                model = params.get("model", [""])[0]
                evidence = evidence_payload(query, cutoff or None, model or None) if query else None
                program_query = params.get("pq", [""])[0] if params.get("mode", [""])[0] == "program" else ""
                program_model = params.get("pm", [""])[0]
                program_evidence = program_payload(program_query, program_model) if program_query else None
                self.respond(200, render_html(status_payload(), query, cutoff, model, evidence,
                                              program_query, program_model, program_evidence), "text/html")
            else:
                self.respond(404, json.dumps({"error": "not found"}), "application/json")
        except (ValueError, KeyError) as exc:
            self.respond(400, json.dumps({"error": str(exc)}), "application/json")

    def do_POST(self) -> None:
        try:
            if self.path not in {"/api/classify", "/classify"}:
                self.respond(404, json.dumps({"error": "not found"}), "application/json")
                return
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 10000:
                raise ValueError("Request must contain 1–10000 bytes")
            content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            body = self.rfile.read(length).decode("utf-8")
            if self.path == "/api/classify" and content_type == "application/json":
                description = json.loads(body)["description"]
                result = classify_payload(description)
                self.respond(200, json.dumps(result), "application/json")
            elif self.path == "/classify" and content_type == "application/x-www-form-urlencoded":
                description = parse_qs(body, keep_blank_values=True).get("description", [""])[0]
                result = classify_payload(description)
                label = result["label"] or "abstain"
                page = ("<!doctype html><html lang='en'><meta charset='utf-8'>"
                        "<title>Phone screening result</title><body style='font:18px system-ui;max-width:650px;margin:3rem auto;padding:1rem'>"
                        f"<h1>Product type: {html.escape(label)}</h1>"
                        "<p>This is a product-type screen, not a safety or recall decision. "
                        "The model was tested on a small selected set; its scores are not probabilities.</p>"
                        "<a href='/'>Back to dashboard</a></body></html>")
                self.respond(200, page, "text/html")
            else:
                raise ValueError("Unsupported content type")
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            self.respond(400, json.dumps({"error": str(exc)}), "application/json")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Use a port between 1024 and 65535")
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"RESOLVE AI investigation lab: http://127.0.0.1:{args.port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
