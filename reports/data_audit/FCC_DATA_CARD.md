# FCC CGB Consumer Complaints public-view data card

**Publisher:** Federal Communications Commission (FCC). **Official view:** https://opendata.fcc.gov/Consumer/CGB-Consumer-Complaints-Data/3xyp-aqkj. **Schema:** https://opendata.fcc.gov/api/views/3xyp-aqkj/columns.json. **Acquired:** 26 October 2026. **Snapshot:** `data/raw/fcc/20261026T173651Z/`; separate hashes are in each manifest.

## Population and sampling

The public view contains individual informal consumer-complaint metadata selected by consumers. The FCC states that it does not verify the allegations. The local audit saved the official column schema and the **latest 100 IDs**, selecting only ticket ID, ticket-created time, form, method, and issue. This is an intentional privacy-minimized, nonrandom sample; its statistics do not estimate whole-view missingness or issue prevalence.

## Schema and narrative gate

The published schema includes ticket and issue dates, form, method, issue, phone-number fields, and location fields. **No field is identified as an individual free-text complaint narrative.** In the sampled fields, all 100 records have ticket IDs, timestamps, forms, and issue values; 5 lack a method. Sample `issue` values range from 5 to 64 characters and have 11 distinct values, consistent with structured issue labels. They must not be rendered into invented narratives. The public-narrative task is therefore **excluded for this view**. This finding says nothing about private FCC submissions or other data sources.

## Role and limits

FCC data remains a separate structured metadata and distribution-monitoring lane. It is not joined to CPSC safety reports as a shared supervised target. Structured prediction would require a separately audited nontrivial label and proof that predictors were available at the declared prediction time. Phone and location fields are not in the saved sample or prototype display. Exact source licensing and any redistribution requirements must be reviewed before publication.
