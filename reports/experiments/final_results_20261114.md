# Coding results summary — 14 November 2026

All tables are generated from saved JSON reports. Counts describe selected reviewed cases or controlled local faults, not population performance.

## Eligibility classification (held-back 2026 set, n=35)

| Model | Accuracy | Macro-F1 | Coverage |
|---|---:|---:|---:|
| Majority | 0.371 | 0.271 | 1.000 |
| TF-IDF centroid | 0.800 | 0.794 | 1.000 |
| TF-IDF logistic | 0.371 | 0.271 | 1.000 |

Selected centroid warm single-record inference: median 0.141 ms, p95 0.393 ms. Local process timing only.

![Classifier performance](../figures/classifier_20261114.png)

## Retrieval and answer usefulness

| Lane and version | Reviewed questions | Answerable | Recall@3 | Correct abstentions | False citations |
|---|---:|---:|---:|---:|---:|
| CPSC recall v2 | 5 | 3 | 1.00 | 2/2 | 0 |
| Manufacturer v1 | 7 | 4 | 1.00 | 0/3 | 3 |
| Manufacturer v2 | 6 | 3 | 1.00 | 3/3 | 0 |

In a four-question, system-name-hidden review of paraphrased answer summaries, the source-bound answer was preferred 4/4 times. Citations were visible and the reviewer had seen the questions before; this is descriptive only.

![Retrieval abstention](../figures/retrieval_20261114.png)

## Input-mix monitoring

| Policy | Alarms in two observed windows before injection | Artificial shift detected | Delay after first shifted window |
|---|---:|---|---:|
| no monitoring | 0 | No | — |
| simple fixed threshold | 1 | Yes | 0 |
| historically calibrated | 0 | Yes | 1 |

The shift was artificial. Two observed windows cannot estimate a real false-alarm rate or establish concept drift.

![Candidate-mix drift](../figures/drift_20261114.png)

## Recovery

The 12 runs cover four logical fault scenarios and three policies. The hash-gated fallback restored the reviewed answers under the two intact-fallback faults and rejected both invalid fallback copies. Timings exclude actual network timeout detection.

![Recovery matrix](../figures/recovery_20261114.png)

## Source files and hashes

- `reports/experiments/eligibility_baselines_final_test_20261111.json` — SHA-256 `a957b294e1535be97ddae55cf0743c833e3277697503f0e9e458de79c63ebe07`
- `reports/experiments/eligibility_selected_model_resource_20261111.json` — SHA-256 `8b0cee14a69688d8aeccc4320582fabe5f2a55be4bcc7e86d3585b9e52df576e`
- `reports/experiments/rag_v2_human_review_evaluation_20261111.json` — SHA-256 `3d4b487be78fa93cf0cfb1767c5f9453469ab34ef07510307612c7ef5896c9a1`
- `reports/experiments/rag_v2_human_review_evaluation_20261111.json` — SHA-256 `3d4b487be78fa93cf0cfb1767c5f9453469ab34ef07510307612c7ef5896c9a1`
- `reports/experiments/manufacturer_v2_human_review_evaluation_20261111.json` — SHA-256 `32fcbf7b773723d379e6e23ef507124df637fb8e0dfffd3b1d8f439f70845aaa`
- `reports/experiments/answer_usefulness_result_20261114.json` — SHA-256 `e28abcab842c8e59d329ece4fdf61e7738d837a2a52c1547361d6f82460ca900`
- `reports/experiments/candidate_mix_calibrated_20261111.json` — SHA-256 `6bd43a801d3b085b665538e26ce439c24ad8f5ed301596b8ebb38e5405c341ff`
- `reports/experiments/monitor_policy_comparison_20261111.json` — SHA-256 `842d97b436ac09628796a7d47155c499a716915964831d0dde478d7773f85b0d`
- `reports/experiments/recovery_fault_matrix_v2_20261114.json` — SHA-256 `361d39563f678be22e14e4a743b7297f9fede8a9618098ce57bd5c1db1bdfa80`

**Limits:** one reviewer, selected questions and reports, two clear handset recall notices, four manufacturer pages. Individual device eligibility and broad real-world quality are unverified.
