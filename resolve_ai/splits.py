"""Validate human annotations and make leakage-checked chronological partitions."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date


def build_splits(candidates: list[dict], annotations: list[dict], taxonomy: dict,
                 train_end: str, validation_end: str,
                 allow_reviewed_subset: bool = False) -> dict:
    if taxonomy.get("status") != "FROZEN" or not taxonomy.get("labels"):
        raise ValueError("A nonempty, FROZEN human hazard taxonomy is required")
    labels = taxonomy["labels"]
    if len(labels) != len(set(labels)) or any(not isinstance(x, str) or not x.strip() for x in labels):
        raise ValueError("Taxonomy labels must be unique nonempty strings")
    try:
        train_date, validation_date = date.fromisoformat(train_end), date.fromisoformat(validation_end)
    except ValueError as exc:
        raise ValueError("Cutoffs must be ISO dates") from exc
    if train_date >= validation_date:
        raise ValueError("Train cutoff must precede validation cutoff")
    by_id = {c["source_record_id"]: c for c in candidates}
    if len(by_id) != len(candidates):
        raise ValueError("Duplicate candidate IDs")
    if not allow_reviewed_subset and len(annotations) != len(candidates):
        raise ValueError("Annotations must cover every candidate exactly once")
    if allow_reviewed_subset and (not annotations or len(annotations) > len(candidates)):
        raise ValueError("Reviewed subset must be nonempty and no larger than the candidate set")
    seen = set()
    eligible = []
    exclusions = Counter()
    for row in annotations:
        rid = row.get("report_id", "").strip()
        if rid not in by_id or rid in seen:
            raise ValueError(f"Unknown or repeated annotation ID: {rid}")
        seen.add(rid)
        decision = row.get("human_eligible", "").strip().lower()
        if decision not in {"yes", "no"}:
            raise ValueError(f"Unresolved eligibility for {rid}")
        if not row.get("reviewer", "").strip() or row.get("adjudication_status", "").strip().lower() != "final":
            raise ValueError(f"Missing reviewer or final adjudication for {rid}")
        label = row.get("hazard_label", "").strip()
        if decision == "yes":
            if label not in labels:
                raise ValueError(f"Missing or invalid hazard label for {rid}")
            if row.get("exclusion_reason", "").strip():
                raise ValueError(f"Eligible row has exclusion reason: {rid}")
            eligible.append((by_id[rid], label))
        else:
            if label:
                raise ValueError(f"Excluded row has hazard label: {rid}")
            if not row.get("exclusion_reason", "").strip():
                raise ValueError(f"Excluded row needs reason: {rid}")
            exclusions[row["exclusion_reason"].strip()] += 1
    if not allow_reviewed_subset and seen != set(by_id):
        raise ValueError("Annotation coverage mismatch")
    if not eligible:
        raise ValueError("No eligible smartphone records")
    if allow_reviewed_subset:
        # A reviewed group must be selected in full so related unreviewed records
        # cannot later be added to a different training or evaluation partition.
        candidate_groups = defaultdict(set)
        for candidate in candidates:
            candidate_groups[candidate["group_id"]].add(candidate["source_record_id"])
        reviewed_groups = {by_id[rid]["group_id"] for rid in seen}
        for group_id in reviewed_groups:
            if not candidate_groups[group_id] <= seen:
                raise ValueError(f"Reviewed subset cuts duplicate group: {group_id}")
    grouped = defaultdict(list)
    for candidate, label in eligible:
        grouped[candidate["group_id"]].append((candidate, label))
    partitions = {"train": [], "validation": [], "test": []}
    for group_id, members in grouped.items():
        dates = [date.fromisoformat(c["published_at"]) for c, _ in members]
        names = {"train" if d <= train_date else "validation" if d <= validation_date else "test" for d in dates}
        if len(names) != 1:
            raise ValueError(f"Duplicate group crosses chronological boundary: {group_id}")
        name = names.pop()
        for candidate, label in members:
            partitions[name].append({"record_id": candidate["record_id"],
                                     "source_record_id": candidate["source_record_id"],
                                     "group_id": group_id, "published_at": candidate["published_at"],
                                     "hazard_label": label})
    if any(not records for records in partitions.values()):
        raise ValueError("Every chronological partition must contain eligible records")
    for records in partitions.values():
        records.sort(key=lambda r: (r["published_at"], r["source_record_id"]))
    return {"status": "READY_FOR_REVIEW", "train_end": train_end,
            "validation_end": validation_end, "candidate_count": len(candidates),
            "review_scope": "REVIEWED_SUBSET" if allow_reviewed_subset else "FULL_CANDIDATE_SET",
            "reviewed_count": len(seen), "unreviewed_count": len(candidates) - len(seen),
            "eligible_count": len(eligible), "excluded_count": sum(exclusions.values()),
            "exclusion_reasons": dict(exclusions),
            "class_counts": {name: dict(Counter(r["hazard_label"] for r in rows))
                             for name, rows in partitions.items()},
            "group_counts": {name: len({r["group_id"] for r in rows})
                             for name, rows in partitions.items()},
            "partitions": partitions}


def build_eligibility_splits(candidates: list[dict], annotations: list[dict],
                             train_end: str, validation_end: str) -> dict:
    """Propose chronological S/N partitions from an explicit final-reviewed subset."""
    try:
        train_date, validation_date = date.fromisoformat(train_end), date.fromisoformat(validation_end)
    except ValueError as exc:
        raise ValueError("Cutoffs must be ISO dates") from exc
    if train_date >= validation_date:
        raise ValueError("Train cutoff must precede validation cutoff")
    by_id = {candidate["source_record_id"]: candidate for candidate in candidates}
    if len(by_id) != len(candidates):
        raise ValueError("Duplicate candidate IDs")
    if not annotations or len(annotations) > len(candidates):
        raise ValueError("Expected a nonempty reviewed subset")
    partitions = {"train": [], "validation": [], "test": []}
    seen = set()
    for annotation in annotations:
        rid = annotation.get("report_id", "").strip()
        if rid not in by_id or rid in seen:
            raise ValueError(f"Unknown or repeated annotation ID: {rid}")
        seen.add(rid)
        decision = annotation.get("human_eligible", "").strip().lower()
        if decision not in {"yes", "no"}:
            raise ValueError(f"Unresolved eligibility for {rid}")
        if (not annotation.get("reviewer", "").strip()
                or annotation.get("adjudication_status", "").strip().lower() != "final"):
            raise ValueError(f"Missing reviewer or final adjudication for {rid}")
        candidate = by_id[rid]
        published = date.fromisoformat(candidate["published_at"])
        name = "train" if published <= train_date else (
            "validation" if published <= validation_date else "test"
        )
        partitions[name].append({
            "record_id": candidate["record_id"],
            "source_record_id": rid,
            "group_id": candidate["group_id"],
            "published_at": candidate["published_at"],
            "eligibility_label": "smartphone" if decision == "yes" else "not_smartphone",
        })
    candidate_groups = defaultdict(set)
    for candidate in candidates:
        candidate_groups[candidate["group_id"]].add(candidate["source_record_id"])
    reviewed_groups = {by_id[rid]["group_id"] for rid in seen}
    for group_id in reviewed_groups:
        if not candidate_groups[group_id] <= seen:
            raise ValueError(f"Reviewed subset cuts duplicate group: {group_id}")
    group_partitions = defaultdict(set)
    for name, rows in partitions.items():
        for row in rows:
            group_partitions[row["group_id"]].add(name)
    for group_id, names in group_partitions.items():
        if len(names) > 1:
            raise ValueError(f"Duplicate group crosses chronological boundary: {group_id}")
    for name, rows in partitions.items():
        if {row["eligibility_label"] for row in rows} != {"smartphone", "not_smartphone"}:
            raise ValueError(f"Both eligibility classes required in {name}")
        rows.sort(key=lambda row: (row["published_at"], row["source_record_id"]))
    return {
        "status": "READY_FOR_REVIEW",
        "target": "smartphone_handset_eligibility",
        "review_scope": "REVIEWED_SUBSET",
        "train_end": train_end,
        "validation_end": validation_end,
        "candidate_count": len(candidates),
        "reviewed_count": len(seen),
        "unreviewed_count": len(candidates) - len(seen),
        "class_counts": {name: dict(Counter(row["eligibility_label"] for row in rows))
                         for name, rows in partitions.items()},
        "group_counts": {name: len({row["group_id"] for row in rows})
                         for name, rows in partitions.items()},
        "partitions": partitions,
    }
