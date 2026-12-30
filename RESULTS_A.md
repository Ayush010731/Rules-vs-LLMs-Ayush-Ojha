# Project A • Salary tax experiment

## Evidence
Official calculator checks with evidence **0/30**. Mismatches []. Unfilled rows are pending. Internal exactness uses an independent cumulative-rate oracle, not official certification.
The parser returned all 25 labelled profiles exactly and requested clarification on 26/26 ambiguous examples. This is a curated regression set, not an estimate for unseen language.

|Engine|FY|Both totals exact|Same pair as first on T0013, [old,new]|Median / p95 ms|Marginal API cost per 1,000|Audit|
|---|---|---|---|---|---|---|
|hand|2024-25|429/429|10/10 [195000, 88400]|0.1203 / 0.2449|$0|Clause ledger|
|hand|2025-26|429/429|10/10 [195000, 26000]|0.1228 / 0.1928|$0|Clause ledger|
|compiled|2024-25|429/429|10/10 [195000, 88400]|0.0990 / 0.1355|$0|Clause ledger|
|compiled|2025-26|429/429|10/10 [195000, 26000]|0.1373 / 0.2192|$0|Clause ledger|
|query gemini-3.1-flash-lite|2024-25|0/1, 0 invalid, 1 silent|6/6 [192400, 119600]|2330.3735 / 2330.3735|$0 within free quota, 1173000 tokens/1k|unverified|
|query gemini-3.1-flash-lite|2025-26|not measured|—|—|—|unverified|

One pass over 429 profiles per FY locally. T0013 is ₹13 lakh gross. Ten separate repeat calls per measured engine and year. Timings exclude UI and text parsing. See data/timings.json in project_a. Query uses Gemini network time including response decoding, no cache for repeats. A missing query row means no evidence. Partial rows use only observed first attempts. No hosting cost or paid-tier extrapolation. Model traces are claims until reconciled. Offline modes share arithmetic, so agreement between them is not independent evidence.

## Task 5 • Budget replay
FY 2025-26 changes the new schedule and s87A. At ₹13 lakh gross the new amount moves from ₹88,400 to ₹26,000. Old logic stays fixed.

|Path|Load ms|Load + regression ms|Silent wrong pairs with stale FY|Wrong after switch|
|---|---|---|---|---|
|hand|0.0094|49.162|335|0|
|compiled|1.6259|53.452|335|0|
|query (load text only)|1.1499|see live coverage above|unmeasured|see query rows|

Deliberate wrong-year replay simulates stale policy routing. Those calls succeeded with incorrect tax, especially near ₹12 lakh taxable. No exceptions in local replay. Hand changed a policy branch. Compiled changed a versioned table. Query changed the supplied text. These are measured machine times for applying existing artifacts. Human editing, review and original LLM compilation were not timed. No inference about live failure rates without live observations.

## Final design • 100,000 users
Use a **rule** parser with field-level validation and confirmation. It abstained on all 26 labelled unclear cases. Keep a structured form for unsupported wording. Only trial an **LLM** extractor behind confirmation once held-out data shows fewer unnecessary questions without increased wrong fields. Keep personal details out of the model benchmark.

Ship the **hand rules** for calculation, recommendation and clause ledger. Both local paths achieved 429/429 in the new year. The hand path has no model dependency or compilation approval step. The local timings measure one process, not production capacity. Use stateless replicas, load tests, immutable year routing and aggregate metrics. Keep **hybrid** compilation as an offline second policy draft. It cannot establish its own correctness. Avoid query-time LLM tax because correctness and trace reliability remain unproven at full scale.

Before release, complete official checks, resolve mismatches and obtain tax-domain review. For each Budget pin the Act and FY, add boundary cases before changing rules, diff compiled tables against independently reviewed rates, run both years, and block incorrect or unknown versions. Shadow the release on synthetic samples, canary by FY, record policy version with each response and roll back on discrepancies.
