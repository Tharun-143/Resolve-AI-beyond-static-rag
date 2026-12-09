# CPSC SaferProducts public export data card

**Publisher:** U.S. Consumer Product Safety Commission (CPSC). **Official discovery:** https://www.saferproducts.gov/PublicSearch. **Download:** https://www.saferproducts.gov/SPDB.zip. **Acquired:** 26 October 2026. **Snapshot:** `data/raw/cpsc/20261026T173834Z/SPDB.zip`, SHA-256 `fa6efdea86eb037b13cdcbd2f266f6d261819ad82782c9ac0f408bc32a088812`.

## Population and records

The public export contains reports of harm or potential harm and recall/repair records published through SaferProducts. It is a selected reporting database, not a representative sample of products or consumers. Its incident narratives are submitter allegations. The included `IncidentReports.csv` has **70,000 rows**, with publication dates from **13 May 2011 to 23 October 2026**. `Recalls.csv` has two sections: **1 repair record** and **10,058 recall records**; the recall section has title, date, summary, recall number, and recall URL. The first-line disclaimer states that CPSC does not guarantee the database's accuracy, completeness, or adequacy.

## Schema and quality

Incident records include report ID, report/publication dates, product description/category/type, brand/model, incident description, and reported primary-victim severity. In this snapshot there are **0 missing report IDs**, **0 duplicate report IDs**, **0 malformed-width incident rows**, and **70,000 parseable publication dates**. There is **1 missing incident description**, **2 missing product types**, **2,005 missing brands**, and **10,529 missing model names or numbers**. The recall section has **2 missing summaries**. See `milestone2_20261026T173834Z_v2.json` for full counts and code-linked details.

The severity field reports what was submitted, not an expert hazard rating or verified outcome. An incident's report date precedes or differs from public availability; the proposed historical evaluation uses **Publication Date** as its available-time proxy. If revisions or posting delays matter, this proxy must be reassessed. The corrected audit is `milestone2_20261026T173834Z_v3.json`; earlier v1/v2 files are superseded.

## Smartphone-only scope

A broad keyword screen produced 591 product-field candidates, 244 incident-only mentions, and 230 additional telephone-type records without keyword hits. These strata contain accessories and unrelated products. The 80-row pilot and 1,065-row full queue are unannotated. The curated index holds source references, hashes, and provisional singleton groups, with no persisted incident narratives or model identifiers. **No eligible-smartphone count, inclusion precision, filter recall, or final label support is established yet.** The user approved smartphones only, so no broader consumer-electronics data will be silently included.

## Privacy and use

The raw export may contain contact details and narrative details. It stays in `data/raw/`, excluded by `.gitignore`; reports carry aggregate counts only. Automated redaction is not treated as complete de-identification. Do not publish raw narratives, send them to external models, or redistribute the snapshot without reviewing institutional requirements and source terms.
