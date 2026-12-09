"""Create source-linked result tables and static research figures."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
INPUTS = {
    "classifier": "reports/experiments/eligibility_baselines_final_test_20261111.json",
    "resources": "reports/experiments/eligibility_selected_model_resource_20261111.json",
    "recall": "reports/experiments/rag_v2_human_review_evaluation_20261111.json",
    "manufacturer_v1": "reports/experiments/rag_v2_human_review_evaluation_20261111.json",
    "manufacturer_v2": "reports/experiments/manufacturer_v2_human_review_evaluation_20261111.json",
    "usefulness": "reports/experiments/answer_usefulness_result_20261114.json",
    "drift": "reports/experiments/candidate_mix_calibrated_20261111.json",
    "monitor_comparison": "reports/experiments/monitor_policy_comparison_20261111.json",
    "recovery": "reports/experiments/recovery_fault_matrix_v2_20261114.json",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--figure-dir", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()
    data = {name: json.loads((ROOT / path).read_text(encoding="utf-8")) for name, path in INPUTS.items()}
    figures = {name: args.figure_dir / f"{name}_20261114.png"
               for name in ("classifier", "retrieval", "drift", "recovery")}
    outputs = [args.output, args.manifest, *figures.values()]
    if any(path.exists() for path in outputs):
        raise ValueError("Output already exists; use new versioned paths")
    args.figure_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "figure.dpi": 140, "savefig.dpi": 180})

    classifier = data["classifier"]
    models = ["majority", "tfidf_centroid", "tfidf_logistic"]
    labels = ["Majority", "TF-IDF centroid", "TF-IDF logistic"]
    fig, ax = plt.subplots(figsize=(7, 4))
    x = range(len(models))
    ax.bar([i - .18 for i in x], [classifier[m]["accuracy"] for m in models], .36,
           label="Accuracy", color="#21618c")
    ax.bar([i + .18 for i in x], [classifier[m]["macro_f1"] for m in models], .36,
           label="Macro-F1", color="#4aa3a2")
    ax.set(ylim=(0, 1), ylabel="Score", xticks=list(x), xticklabels=labels,
           title="Eligibility classification: held-back 2026 cases (n=35)")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=.2)
    fig.tight_layout()
    fig.savefig(figures["classifier"])
    plt.close(fig)

    recall = data["recall"]["summaries"]["recall"]
    m1 = data["manufacturer_v1"]["summaries"]["manufacturer"]
    m2 = data["manufacturer_v2"]
    fig, ax = plt.subplots(figsize=(8, 4))
    names = ["Recall v2\n2 negative", "Manufacturer v1\n3 negative", "Manufacturer v2\n3 negative"]
    values = [recall["unanswerable_abstention_rate"], m1["unanswerable_abstention_rate"],
              m2["unanswerable_abstention_rate"]]
    bars = ax.bar(names, values, color=["#21618c", "#bb6b4a", "#4aa3a2"], width=.65)
    ax.bar_label(bars, labels=["2/2", "0/3", "3/3"], padding=3)
    ax.set(ylim=(0, 1.12), ylabel="Correct abstention fraction",
           title="Unsupported-question abstention in small reviewed sets")
    ax.grid(axis="y", alpha=.2)
    fig.tight_layout()
    fig.savefig(figures["retrieval"])
    plt.close(fig)

    drift = data["drift"]
    calibration = drift["calibration_windows"]
    later = drift["evaluation_windows"]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot([r["year"] for r in calibration], [r["js_divergence_bits"] for r in calibration],
            "o-", color="#738596", label="Calibration years")
    ax.plot([r["year"] for r in later], [r["js_divergence_bits"] for r in later],
            "o-", color="#21618c", label="Held-later years")
    ax.axhline(drift["threshold_js_bits"], color="#bb6b4a", linestyle="--",
               label="Historical threshold")
    ax.set(xlabel="Year", ylabel="Jensen-Shannon divergence (bits)",
           title="Screened candidate mix relative to 2011–2015 reference")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=.2)
    fig.tight_layout()
    fig.savefig(figures["drift"])
    plt.close(fig)

    recovery = data["recovery"]
    faults = recovery["faults"]
    policies = recovery["policies"]
    matrix = [[int(next(row for row in recovery["runs"]
                        if row["fault"] == fault and row["policy"] == policy)["restoration_criterion_met"])
               for policy in policies] for fault in faults]
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.imshow(matrix, cmap="Blues", vmin=0, vmax=1, aspect="auto")
    for i, row in enumerate(matrix):
        for j, value in enumerate(row):
            ax.text(j, i, "Restored" if value else "No", ha="center", va="center",
                    color="white" if value else "#172331", fontsize=9)
    ax.set(xticks=range(len(policies)), xticklabels=[s.replace("_", "\n") for s in policies],
           yticks=range(len(faults)), yticklabels=[s.replace("_", " ") for s in faults],
           title="Controlled local recovery: predefined restoration criterion")
    fig.tight_layout()
    fig.savefig(figures["recovery"])
    plt.close(fig)

    resource = data["resources"]["partitions"]["test"]["single_record_warm_ms"]
    use = data["usefulness"]
    monitor = data["monitor_comparison"]["results"]
    lines = [
        "# Coding results summary — 14 November 2026", "",
        "All tables are generated from saved JSON reports. Counts describe selected reviewed cases or controlled local faults, not population performance.", "",
        "## Eligibility classification (held-back 2026 set, n=35)", "",
        "| Model | Accuracy | Macro-F1 | Coverage |", "|---|---:|---:|---:|",
        *[f"| {label} | {classifier[model]['accuracy']:.3f} | {classifier[model]['macro_f1']:.3f} | {classifier[model]['coverage']:.3f} |"
          for model, label in zip(models, labels)], "",
        f"Selected centroid warm single-record inference: median {resource['median']:.3f} ms, p95 {resource['p95']:.3f} ms. Local process timing only.", "",
        f"![Classifier performance](../figures/{figures['classifier'].name})", "",
        "## Retrieval and answer usefulness", "",
        "| Lane and version | Reviewed questions | Answerable | Recall@3 | Correct abstentions | False citations |",
        "|---|---:|---:|---:|---:|---:|",
        f"| CPSC recall v2 | {recall['n_scored']} | {recall['n_answerable']} | {recall['mean_recall_at_3']:.2f} | 2/2 | {recall['false_citation_count']} |",
        f"| Manufacturer v1 | {m1['n_scored']} | {m1['n_answerable']} | {m1['mean_recall_at_3']:.2f} | 0/3 | {m1['false_citation_count']} |",
        f"| Manufacturer v2 | {m2['n_scored']} | {m2['n_answerable']} | {m2['mean_recall_at_3']:.2f} | 3/3 | {m2['false_citation_count']} |",
        "", f"In a four-question, system-name-hidden review of paraphrased answer summaries, the source-bound answer was preferred {use['source_bound_preferred']}/4 times. Citations were visible and the reviewer had seen the questions before; this is descriptive only.", "",
        f"![Retrieval abstention](../figures/{figures['retrieval'].name})", "",
        "## Input-mix monitoring", "",
        "| Policy | Alarms in two observed windows before injection | Artificial shift detected | Delay after first shifted window |",
        "|---|---:|---|---:|",
        *[f"| {name.replace('_', ' ')} | {monitor[name]['alarms_before_injection']} | {'Yes' if monitor[name]['known_injection_detected'] else 'No'} | {monitor[name]['detection_delay_windows_after_first_injection'] if monitor[name]['detection_delay_windows_after_first_injection'] is not None else '—'} |"
          for name in ("no_monitoring", "simple_fixed_threshold", "historically_calibrated")],
        "", "The shift was artificial. Two observed windows cannot estimate a real false-alarm rate or establish concept drift.", "",
        f"![Candidate-mix drift](../figures/{figures['drift'].name})", "",
        "## Recovery", "",
        "The 12 runs cover four logical fault scenarios and three policies. The hash-gated fallback restored the reviewed answers under the two intact-fallback faults and rejected both invalid fallback copies. Timings exclude actual network timeout detection.", "",
        f"![Recovery matrix](../figures/{figures['recovery'].name})", "",
        "## Source files and hashes", "",
        *[f"- `{path}` — SHA-256 `{digest(ROOT / path)}`" for path in INPUTS.values()], "",
        "**Limits:** one reviewer, selected questions and reports, two clear handset recall notices, four manufacturer pages. Individual device eligibility and broad real-world quality are unverified.", "",
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines))
    manifest = {"status": "RESULTS_PACKAGE_GENERATED", "matplotlib_version": matplotlib.__version__,
                "inputs": {name: {"path": path, "sha256": digest(ROOT / path)} for name, path in INPUTS.items()},
                "outputs": {"table": {"path": str(args.output), "sha256": digest(args.output)},
                            "figures": {name: {"path": str(path), "sha256": digest(path)}
                                        for name, path in figures.items()}},
                "note": "Static figures show saved aggregate results only; no inferential error bars due to tiny selected samples."}
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    with args.manifest.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"status": manifest["status"], "figures": len(figures),
                      "table": str(args.output)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
