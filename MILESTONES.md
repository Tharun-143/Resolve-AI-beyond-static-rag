# Project milestones — 6 November 2026

**Execution order:** Finish all six [coding milestones](CODING_MILESTONES.md) and their empirical checks before starting the final thesis DOCX. This page is the broader project overview.

**Thesis:** Enhancing RAG Through Knowledge Drift Detection and Machine Learning-Based Adaptive Recovery  
**Approved domain:** smartphone handset safety reports only. FCC complaints remain a separate structured-data audit, not a shared safety label source.

| Milestone | Plain-language result | Done when | Current state |
|---|---|---|---|
| 1. Verify the data | Official sources, hashes, data cards, source limitations, and candidate coverage are recorded. | Reproducible acquisition and auditable row accounting; feasibility gates reported honestly. | Mostly done. CPSC/FCC snapshots and audit complete. Smartphone eligibility and source-use review remain open. |
| 2. Build a trustworthy smartphone dataset | Review candidate reports, check for missed phones, settle hazard categories, group related records, and freeze time-based splits. | Human-reviewed eligibility and labels, documented disagreements, class/year support, no group leakage, untouched test set. | In progress. 1,065 unverified candidates; 80-row pilot, 60-row outside-screen probe, and full queue need human review. |
| 3. Deliver a working prototype | A simple classifier, official recall retrieval, citations, abstention, and a local review interface work together on real eligible records. | Reproducible startup, real-record demonstration, source-linked evidence, negative and uncertain cases handled safely. | Majority and TF-IDF baseline code, retrieval, and abstention components exist. Training, evaluation, and integrated UI remain. |
| 4. Measure drift and recovery | Replay chronological data, log alarms and controlled faults, validate fallback/rollback, compare against baselines. | Frozen protocol, complete run logs, measured quality/latency/cost, uncertainty and failed runs reported. | Monitor and controller code exist; no empirical results yet. |
| 5. Finish thesis and handover | Evidence-grounded thesis in the university format, verified references, figures, setup instructions, and demo. | All numbers trace to run artifacts; DOCX rendered and checked; demo reproduces the claims. | Starts after coding and evaluation. Dissertation I draft exists. |

## Immediate sequence

1. Finish the 80-row eligibility pilot and 60-row outside-screen coverage check with a human reviewer. I will summarize outcomes and revise the screen and eligibility/hazard guide without changing the smartphone-only scope.
2. Review the full candidate queue, record independent review and disagreements where feasible, then freeze the taxonomy and chronological split.
3. Execute the prototype and experiments only on reviewed data, preserving the untouched test set.
4. Only after coding and evaluation, write the thesis from verified artifacts and check its layout against the supplied university template.

**Human decisions required:** report eligibility and final hazard labels cannot honestly be represented as independent human ground truth if I assign them alone. The student or an authorized reviewer must validate them. I will prepare the review workflow, code, checks, analysis, and manuscript. The supplied university template is the formatting source. The user confirmed **DOCX only** for final delivery; the submission date remains unknown.

**Completion rule:** A milestone is complete only when its stated evidence exists. Implemented code, draft labels, and planned experiments are not measured research results.
