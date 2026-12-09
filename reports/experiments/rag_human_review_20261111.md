# RAG question review — 11 November 2026

This is a check of **two saved CPSC smartphone recall notices**, not a search of every recall in the world. Please read the two official notices:

- **16266:** [Original Galaxy Note7 recall](https://www.cpsc.gov/Recalls/2016/Samsung-Recalls-Galaxy-Note7-Smartphones)
- **17011:** [Expanded Galaxy Note7 recall, including replacement phones](https://www.cpsc.gov/Recalls/2017/Samsung-Expands-Recall-of-Galaxy-Note7-Smartphones-Based-on-Additional-Incidents-with-Replacement-Phones)

For each question below, say which notice **directly supports an answer**: `16266`, `17011`, `BOTH`, `NONE`, or `UNSURE`. `NONE` means neither of these two notices supports the question; it does **not** mean the phone is safe or that no other recall exists. Look at the product/model and any special detail in the question. A phone accessory does not count as a smartphone handset.

| ID | Question | Model provided | Your answer |
|---|---|---|---|
| R01 | My Galaxy Note7 gets very hot during charging. Is there an official recall notice? | Galaxy Note7 | |
| R02 | Does CPSC have a fire-hazard notice for the Samsung Galaxy Note7? | Galaxy Note7 | |
| R03 | I received a replacement Galaxy Note7. Is there a recall notice for replacement devices? | Galaxy Note7 | |
| R04 | My Galaxy Note7 shows a green battery icon. Does an official notice mention that? | Galaxy Note7 | |
| R05 | Is there a recall for a hot Pixel 7 Pro? | Pixel 7 Pro | |
| R06 | Does a Galaxy S7 Edge fire report match these notices? | Galaxy S7 Edge | |
| R07 | My iPhone 15 Pro Max battery swelled. Is a recall notice in this saved set? | iPhone 15 Pro Max | |
| R08 | Is a Google Pixel 7a included in these recall notices? | Google Pixel 7a | |
| R09 | A camera grip for an iPhone is overheating. Is this a smartphone handset recall? | iPhone | |
| R10 | A phone charger sparks. Which smartphone handset recall applies? | No exact model | |
| R11 | A Samsung phone caught fire. Which exact smartphone model is recalled? | No exact model | |
| R12 | Does a Galaxy Note70 have a recall notice in this set? | Galaxy Note70 | |

Reply in one line, for example: `R01 BOTH, R02 BOTH, R03 17011, ...`. You can use `UNSURE` for any row; the scorer will exclude it and report how many were excluded.

The query queue is frozen in `rag_review_queue_20261111.json` and bound to CPSC API snapshot SHA-256 `0b569841cc3c30f4744dc5afd01fde1fdb71788db8862f57eef7b18a2f665164`. These questions were prepared after the retrieval code, so a reviewed score will describe this small challenge set only. The two Note7 notices are related and do not represent diverse smartphone models.
