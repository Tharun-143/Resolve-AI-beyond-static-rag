# RESOLVE AI research prototype

Code and audit records for **Enhancing RAG Through Knowledge Drift Detection and Machine Learning-Based Adaptive Recovery**. Scope: smartphone handsets only. The thesis DOCX is a later phase; this folder tracks the coding and measured evidence.

Start with [CODING_MILESTONES.md](CODING_MILESTONES.md) and [PROJECT_STATUS.md](PROJECT_STATUS.md). The [experiment protocol](EXPERIMENT_PROTOCOL.md) records what was frozen before each evaluation and what remains exploratory.

## Current measured state

- **Data and eligibility:** 116 user-reviewed smartphone/not-smartphone cases, frozen chronologically into 62 training, 19 validation, and 35 held-back test cases. This is a selected challenge sample with one human reviewer, not a population estimate. Hazard categories remain exploratory.
- **Classifier:** TF-IDF centroid selected on validation. Held-back test accuracy 0.80 and macro-F1 0.7939. The saved 62-case training artifact reproduces those numbers; cosine scores are not probabilities. Source: `reports/experiments/classifier_artifact_audit_20261111.json`.
- **Recall evidence:** Five fresh human-reviewed questions for recall v2 yielded Recall@3 1.00 and two correct abstentions on two unsupported questions. The saved CPSC phone-query subset contains only two clear handset notices, both Galaxy Note7. It is not a comprehensive recall corpus.
- **Manufacturer evidence:** Six fresh questions for the revised issue-gated retriever yielded Recall@3 1.00, three correct abstentions on three unsupported questions, and no false citations. Four saved official service pages are a separate lane from CPSC recalls. Individual device eligibility is unverified.
- **Drift:** The calibrated candidate-mix monitor did not alarm in held-later 2025 or 2026 windows. A controlled two-window artificial shift caused a warning, then an alarm. This tests input-mix logic, not real concept drift. Selected 2025/2026 classifier quality windows are descriptive only.
- **Answer usefulness:** In a four-question review with system names hidden, the source-bound answer summary was preferred 4/4 times. The shown answers were paraphrased, citations were visible, and the reviewer knew the questions. This is descriptive only.
- **Recovery:** A 12-run local matrix compares no recovery, fixed fallback, and hash-gated fallback across four logical faults. The checked fallback rejects invalid data. An exploratory quality gate registered the revised manufacturer retriever; its gate was devised after labels and is not prospective evidence.
- **Viva investigation website:** Sidebar menus open separate Overview, Investigation, Drift, Recovery, and Results views. Enter a report or choose three prepared stories. Investigation visibly steps through Detect → RAG Search → Verify before showing the model result, exact official excerpts and citations, or safe abstention. Drift and recovery replay controlled experiments. Fourteen local HTTP checks, ten coding-package audit checks, and 61 unit tests pass. [Final result tables and figures](reports/experiments/final_results_20261114.md) are generated from hashed reports.

## Run the local app

Use Python 3.11 or newer. From this project folder:

```powershell
python -m app.server --port 8765
```

Open `http://127.0.0.1:8765/`. The app binds to localhost. It does not store submitted descriptions, and its access log does not print query strings. For a short viva demo, run **Supported Note7**, **Unsupported issue**, then **Verified fallback** with **Fallback hash mismatch**. The product-type screen is not a safety or recall determination. The drift and recovery buttons replay saved controlled experiments.

## Verify the coding artifacts

```powershell
python -m unittest discover -s tests -q
python -m scripts.verify_local_demo --output reports/experiments/local_demo_verification_new.json
python -m scripts.audit_coding_package --output reports/experiments/coding_package_audit_new.json
```

The demo and audit commands create new reports and refuse to overwrite existing ones. Saved reports are under `reports/experiments/`; source snapshots and model artifacts have SHA-256 manifests. The static result figures use the optional versions in `requirements-figures.txt`. Official source acquisition and annotation workflows remain in `resolve_ai/cli.py`, `scripts/`, and [ANNOTATION_GUIDE.md](ANNOTATION_GUIDE.md). Raw incident narratives may contain personal information and should remain in controlled local storage.

## GitHub copy

This repository includes the small saved CPSC recall subset and manufacturer-program index needed to run the local demonstration, with their hash manifests. It omits the bulk incident export, individual annotation worksheets, temporary work, the supplied literature PDF and thesis template, and older thesis drafts. The current thesis draft is included under `Documents/`.

## Interpretation limits

The available reviewed set is small and selected. The retrieval studies have one reviewer and few official notices/pages. No result proves that a particular phone is safe, recalled, or eligible for service. The project does not have verified real drift-event dates, a defensible population false-alarm rate, or prospective challenger-promotion evidence. These limits must remain explicit in the thesis.
