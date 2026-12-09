"""Guarded offline baseline evaluation; no record text leaves the local process."""

from __future__ import annotations

import csv
import io
import zipfile
from collections import Counter
from datetime import date
from pathlib import Path
from time import perf_counter

from .baselines import MajorityBaseline, TfidfCentroidBaseline, TfidfLogisticBaseline, macro_f1
from .redaction import minimize_identifiers


def split_label_key(split: dict) -> str:
    target = split.get("target", "hazard")
    if target == "smartphone_handset_eligibility":
        return "eligibility_label"
    if target == "hazard":
        return "hazard_label"
    raise ValueError(f"Unknown split target: {target}")


def validate_split(split: dict, labels: list[str], *, final: bool = False) -> None:
    if split.get("status") not in {"READY_FOR_REVIEW", "FROZEN"}:
        raise ValueError("Split manifest is not review-ready")
    if final and split["status"] != "FROZEN":
        raise ValueError("Final test evaluation requires a FROZEN split")
    train_end = date.fromisoformat(split["train_end"])
    validation_end = date.fromisoformat(split["validation_end"])
    if train_end >= validation_end:
        raise ValueError("Invalid chronological cutoffs")
    partitions = split.get("partitions", {})
    if set(partitions) != {"train", "validation", "test"} or any(not partitions[k] for k in partitions):
        raise ValueError("All three nonempty partitions are required")
    label_key = split_label_key(split)
    ids, groups = set(), set()
    for name, rows in partitions.items():
        local_groups = set()
        for row in rows:
            rid = row["source_record_id"]
            group = row["group_id"]
            if rid in ids or row.get(label_key) not in labels:
                raise ValueError("Repeated ID or unknown label in split")
            ids.add(rid)
            local_groups.add(group)
            published = date.fromisoformat(row["published_at"])
            expected = "train" if published <= train_end else "validation" if published <= validation_end else "test"
            if name != expected:
                raise ValueError("Record is in the wrong chronological partition")
        if groups & local_groups:
            raise ValueError("Duplicate group crosses partitions")
        groups.update(local_groups)


def load_incident_texts(zip_path: Path, report_ids: set[str]) -> dict[str, str]:
    """Read only requested narratives into memory; never write them to reports."""
    found = {}
    with zipfile.ZipFile(zip_path) as zf, zf.open("IncidentReports.csv") as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
        first = next(reader)
        header = next(reader) if len(first) == 1 and first[0].startswith("Disclaimer:") else first
        if "Report No." not in header or "Incident Description" not in header:
            raise ValueError("Unexpected incident schema")
        for values in reader:
            if len(values) != len(header):
                raise ValueError("Malformed incident row")
            row = dict(zip(header, values))
            rid = row["Report No."].strip()
            if rid in report_ids:
                if rid in found:
                    raise ValueError("Duplicate requested report ID in source")
                found[rid] = minimize_identifiers(row["Incident Description"])
    if set(found) != report_ids:
        raise ValueError("Some split report IDs were not found in the source snapshot")
    return found


def evaluate_baselines(split: dict, labels: list[str], texts: dict[str, str], *, final: bool = False) -> dict:
    validate_split(split, labels, final=final)
    label_key = split_label_key(split)
    partitions = split["partitions"]
    target = "test" if final else "validation"
    needed = {row["source_record_id"] for name in ("train", target) for row in partitions[name]}
    if not needed <= texts.keys():
        raise ValueError("Missing text for train or evaluation records")
    train_rows, eval_rows = partitions["train"], partitions[target]
    train_texts = [texts[row["source_record_id"]] for row in train_rows]
    train_labels = [row[label_key] for row in train_rows]
    eval_texts = [texts[row["source_record_id"]] for row in eval_rows]
    truth = [row[label_key] for row in eval_rows]
    dummy = MajorityBaseline().fit(train_labels)
    tfidf = TfidfCentroidBaseline().fit(train_texts, train_labels)
    result = {"phase": "FINAL_TEST" if final else "DEVELOPMENT_VALIDATION",
            "split_status": split["status"], "train_rows": len(train_rows),
            "evaluation_rows": len(eval_rows), "evaluation_partition": target,
            "missing_train_text": sum(not t.strip() for t in train_texts),
            "missing_evaluation_text": sum(not t.strip() for t in eval_texts),
            "train_class_counts": dict(Counter(train_labels)),
            "evaluation_class_counts": dict(Counter(truth)),
            "majority": macro_f1(truth, dummy.predict(eval_texts), labels),
            "tfidf_centroid": macro_f1(truth, tfidf.predict(eval_texts), labels),
            "privacy_note": "Aggregate metrics only; original narratives are not written to this report."}
    if split.get("target") == "smartphone_handset_eligibility":
        model = TfidfLogisticBaseline("smartphone", l2=0.1).fit(train_texts, train_labels)
        start = perf_counter()
        probabilities = model.predict_proba(eval_texts)
        elapsed = perf_counter() - start
        predictions = ["smartphone" if probability >= 0.5 else "not_smartphone"
                       for probability in probabilities]
        result["tfidf_logistic"] = {
            **macro_f1(truth, predictions, labels),
            "l2": 0.1,
            "decision_threshold": 0.5,
            "brier_score": sum((probability - (label == "smartphone")) ** 2
                               for probability, label in zip(probabilities, truth)) / len(truth),
            "prediction_ms_per_record": 1000 * elapsed / len(eval_texts),
            "probability_note": "Model scores are not independently calibrated; Brier score is exploratory on this small challenge sample.",
        }
    return result
