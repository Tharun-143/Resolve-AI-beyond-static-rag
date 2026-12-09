# CPSC smartphone eligibility review guide

This guide applies first to the 80-row stratified pilot and then to the 1,065-row full queue generated from the official CPSC incident export. Eligibility determines *inclusion*, not defect truth, injury severity, or complaint resolution. Hazard categories below are a draft for pilot revision, not frozen model labels.

## Inclusion rule

Mark `yes` when the reported product is a smartphone handset or an integrated component inside the handset, and the record describes that handset as the object of the incident. A phone's internal battery qualifies when the report concerns the handset itself.

Mark `no` for chargers, cables, cases, standalone replacement batteries, toys, furniture with a phone holder, stickers, generic phone accessories, or a phone mentioned only as context. Mark `uncertain` when the product identity or role cannot be determined from the official record.

Review the original record in the controlled local CPSC snapshot using `report_id`. The queue's redacted product excerpt is a navigation aid, not sufficient evidence for every decision. Do not copy personal details or full incident narratives into the annotation CSV.

The local review CLI keeps the source queue unchanged and records decisions in a separate append-only JSONL log tied to the queue's SHA-256 hash. To inspect the next pilot row and record a decision, run:

```powershell
python -m scripts.review_queue --queue reports/data_audit/cpsc_review_queue_20261026T173834Z.csv --log reports/annotations/pilot_decisions.jsonl show
python -m scripts.review_queue --queue reports/data_audit/cpsc_review_queue_20261026T173834Z.csv --log reports/annotations/pilot_decisions.jsonl record --report-id REPORT_ID --eligible no --reason accessory --reviewer TA --final
python -m scripts.review_queue --queue reports/data_audit/cpsc_review_queue_20261026T173834Z.csv --log reports/annotations/pilot_decisions.jsonl status
```

Use `--eligible yes` without a reason for a handset, and `--eligible uncertain --reason ambiguous_role` when the original record does not settle it. Omit `--final` while a decision needs adjudication. The other controlled uncertainty reasons are `insufficient_product_detail` and `other`. For the full queue, use a separate log and add `--hazard LABEL` only after freezing the taxonomy. Use `export --output PATH --require-final` to create a reviewed CSV; it never overwrites the source queue. Review logs are local and ignored by Git.

## Fields

- `human_eligible`: `yes`, `no`, or `uncertain`.
- `exclusion_reason`: for `no`, use `accessory`, `toy`, `unrelated_product`, `context_mention`, or `other`; leave blank for `yes`. For `uncertain`, briefly state the missing evidence without personal details.
- `reviewer`: reviewer initials or a pseudonymous code.
- `hazard_label`: only for an eligible record after the taxonomy is frozen. Leave blank during the eligibility pilot and for excluded records.
- `adjudication_status`: leave blank during initial review; use `final` only after the decision and any required disagreement resolution are complete.

## Draft hazard task for the pilot

If eligible records support a meaningful hazard task, annotate the *reported issue with the handset*, not a verified defect or injury outcome. Candidate categories for pilot discussion are thermal/overheating, fire/smoke, electrical shock, physical breakage, and other/unclear. These categories may overlap; record such cases in a separate adjudication log before choosing a single-label or multi-label design. Do not force an unclear report into a category. Freeze the taxonomy in a versioned JSON file only after inspecting pilot cases and class support. The source severity field must not be copied into `hazard_label`.

## Review and freeze

Review the original record by ID in the controlled snapshot. A split can cover either the full candidate queue or an explicitly declared reviewed subset. Every record in the chosen review universe needs a final eligibility decision and reviewer; a subset must include complete duplicate groups, and unreviewed candidates remain outside all supervised metrics. Eligible rows also require a label from a frozen taxonomy; excluded rows require a reason. A second independent reviewer should assess a meaningful subset, with disagreements recorded and adjudicated. Record the taxonomy version, reviewer codes, adjudication rules, and agreement analysis. Choose chronological cutoffs only after class and year support is known, then run `scripts.build_frozen_splits` to create a **proposal**. The builder rejects incomplete labels and groups that cross cutoffs. Inspect the proposal, then use `scripts.freeze_split_proposal` with an actual reviewer code and approval note. Only the frozen version can unlock final test evaluation.

All 80 pilot rows and the separate 60-row outside-screen probe have provisional excerpt-only user responses in local decision logs; none is final. The full queue has no final labels. The screen and draft categories are not supervised ground truth.

## Outside-screen coverage check

The 60-row v2 probe sampled 15 records each from battery, charger/adapter, computer/electronic, and other product types **outside** the 1,065-record candidate screen. All 60 were provisionally marked N from excerpts. Any confirmed smartphone missed by the screen requires revising the candidate rule and rebuilding the index before freezing labels or splits. This targeted check can expose misses; 60 reviewed rows cannot prove the screen has perfect recall.
