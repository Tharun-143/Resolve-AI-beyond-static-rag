# Official data audit

## CPSC

The CPSC data page points to the SaferProducts public database export at `https://www.saferproducts.gov/SPDB.zip`. A HEAD request returned 403, but a bounded GET succeeded on 26 October 2026. The 39,598,569-byte ZIP has SHA-256 `fa6efdea86eb037b13cdcbd2f266f6d261819ad82782c9ac0f408bc32a088812` and contains `IncidentReports.csv` and `Recalls.csv`. The incident file has 70,000 rows, an incident-description field, product fields, and publication dates. `Recalls.csv` has two header sections: 1 repair and 10,058 recall rows. The corrected full audit is `reports/data_audit/milestone2_20261026T173834Z_v3.json`; v1 and v2 are superseded because they misparsed the recall sections and incident column list, respectively.

A broad reproducible screen found 591 product-field smartphone keyword candidates across 2011–2026, plus 244 incident-only mentions. Of the 591, 458 use the mixed “Telephones or Telephone Accessories” type and 133 use other types. Another 230 telephone-type rows have no keyword hit. These are screening strata, not validated smartphone counts. A small exploratory look showed phones alongside chargers, cases, toys, and unrelated products. The 80-record pilot and 1,065-record full queue await eligibility annotation. A privacy-minimized candidate index, source hashes, provisional duplicate groups, and null labels are in `data/curated/20261026T173834Z/`. No precision, recall, or class-support claim is made.

A separate 60-record outside-screen probe samples 15 each from battery, charger/adapter, computer/electronic, and other product types. It remains unannotated. The corrected `cpsc_coverage_probe_20261026T173834Z_v2.csv` supersedes the first probe, whose battery stratum also captured chargers. This check may reveal missed smartphones; it does not prove exhaustive screen recall.

An AI-assisted deterministic first pass produced v3 weak-label suggestions for all 1,065 candidates. Its counts and limits are in `reports/data_audit/WEAK_LABEL_STATUS.md`. V1/v2 are superseded but preserved. These are unverified rule outputs and do not pass Gate A or substitute for independent annotation.

Source pages: https://www.cpsc.gov/Data and https://www.saferproducts.gov/PublicSearch.

## FCC

The official dataset is `3xyp-aqkj`. Its column metadata and 100-record sample were archived on 26 October 2026. Listed fields include ticket ID, dates, form, method, issue, phone numbers, and location data; there is no explicit free-text complaint narrative column. The sample selected only non-phone and non-location fields, and all 100 selected rows have a nonempty `issue` value. That value is an issue field, not a narrative. The **public narrative** gate is provisionally failed for this view; no claim is made about private FCC submissions.

Source: https://opendata.fcc.gov/Consumer/CGB-Consumer-Complaints-Data/3xyp-aqkj.

## Gates

- **A, smartphone CPSC coverage:** export, audit, and candidate curation complete; stratified eligibility review and label audit pending. User-approved scope remains smartphones only.
- **B, FCC public narratives:** provisional fail from archived schema and structured-field sample. FCC remains a separate metadata lane.
- **C, access/privacy/quality:** ongoing. Raw data are stored locally with hashes; field minimization is applied to FCC sample. Terms and redistribution need a separate review before publication.

## Recall evidence subset

The official CPSC recall API was queried with `ProductName=phone`, yielding 61 records in the saved snapshot. The evidence-only lexical retriever uses CPSC's exact record URLs and excludes a detected title/URL mismatch in one API record. Results are candidate notices only; product/model applicability and claim support are unverified. This subset is not a complete recall corpus or an evaluated RAG system.

The real-report demonstration for report `20260415-48DF4-2147320564` uses its publication date as the historical cutoff and withholds the incident narrative from CLI output. The phone-recall subset had no exact model string match, so the incident workflow abstained. This does not prove that no applicable official recall exists outside that subset.
