"""Load a hash-checked training-only centroid artifact for local inference."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from .baselines import TfidfCentroidBaseline, tokenize
from .redaction import minimize_identifiers


def classify_text(description: str, artifact_path: Path, expected_sha256: str) -> dict:
    if not description.strip() or len(description) > 5000:
        raise ValueError("Description must contain 1–5000 characters")
    raw = artifact_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Classifier artifact hash mismatch")
    artifact = json.loads(raw)
    if (artifact.get("status") != "TRAINED_FROM_FROZEN_TRAIN_PARTITION"
            or artifact.get("model") != "tfidf_centroid"
            or artifact.get("target") != "smartphone_handset_eligibility"
            or sorted(artifact.get("labels", [])) != ["not_smartphone", "smartphone"]):
        raise ValueError("Unsupported classifier artifact")
    baseline_path = Path(__file__).resolve().parent / "baselines.py"
    if hashlib.sha256(baseline_path.read_bytes()).hexdigest() != artifact["provenance"]["baseline_code_sha256"]:
        raise ValueError("Classifier implementation changed since training")
    model = TfidfCentroidBaseline()
    model.idf = artifact["idf"]
    model.labels = artifact["labels"]
    model.centroids = artifact["centroids"]
    minimized = minimize_identifiers(description)
    result = model.predict_one(minimized)
    vector = model._vector(Counter(tokenize(minimized)))
    label = result["label"]
    display_stopwords = {"a", "an", "and", "are", "as", "at", "by", "for", "has", "have", "i", "in", "is", "it", "its", "my", "of", "on", "or", "the", "this", "to", "was", "with"}
    terms = sorted(({"term": term, "contribution": round(weight * model.centroids[label].get(term, 0.0), 6)}
                    for term, weight in vector.items() if label and term not in display_stopwords
                    and model.centroids[label].get(term, 0.0) > 0),
                   key=lambda item: (-item["contribution"], item["term"]))[:8]
    return {"status": "CLASSIFIED" if result["label"] else "ABSTAIN_NO_KNOWN_TERMS",
            "label": result["label"], "cosine_scores": result["cosine_scores"],
            "top_contributing_terms": terms,
            "score_note": "Cosine similarities are not calibrated probabilities",
            "scope_note": "Eligibility screening only; not a hazard or safety determination. Small selected review set, not population accuracy.",
            "model_artifact_sha256": expected_sha256}
