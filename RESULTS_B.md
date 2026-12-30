# Project B • NYC 311 data quality

**287/288 corrupted batches localized**, with at least one correct row and category. The selected pipeline raised at least one alert on **2/24 controls**. Inspect row coverage before using a detector to block reporting.

## 2023 source profile

[NYC Open Data · erm2-nwe9](https://data.cityofnewyork.us/resource/erm2-nwe9.csv) returned 3,224,723 creations from Jan 1 inclusive to Jan 1, 2024 exclusive. Server aggregates cover the full year. Local analysis uses 18,000 projected rows, the first 1,500 on the 15th of each month by creation time and key. This overweights early hours. Examples are request keys. Missing values measure completeness and do not prove a defect.

|Field or issue|Annual nulls or violations|Sample count|Example keys|
|---|---:|---:|---|
|unique_key|0|0||
|created_date|0|0||
|closed_date|59,852|265|56525372, 56833408, 56819128|
|agency|0|0||
|complaint_type|0|0||
|descriptor|39,318|334|56800229, 56802786, 56807865|
|incident_zip|38,520|687|56529684, 56536165, 56533187|
|borough|0|0||
|latitude|48,579|341|56530078, 56533187, 56537742|
|longitude|48,579|341|56530078, 56533187, 56537742|
|status|0|0||
|resolution_description|44,612|35|56529351, 57038747, 57053319|
|Closed before created|4,313|0|59871154, 59871155, 59878738|
|Closed without closed_date|not queried|211|57896350, 58197600, 58196018|
|Unspecified borough|not queried|408|56533187, 56810225, 57052817|
|Coordinate pair absent|not queried|341|56530078, 56533187, 56537742|
|Possible contact text|not queried|461|56535273, 56535183, 56533117|

Reversed dates use examples from a separate full-year query. Request 59871154 was created 2023-12-29T09:38:00.000 but closed 2023-12-28T09:37:00.000. Quarantine negative durations before computing service times. Closed tickets without dates need reconciliation. Contact matches include public service numbers. Never assume every hit is private data.

## Experiment

Eligible rows by split were [5843, 5654, 5358] for Jan–Apr fitting, May–Aug selection and Sep–Dec testing. Controls use complete closed records with unique keys, plausible coordinates and nonnegative durations. This is a proxy for clean data. Semantic noise can remain. Results are conditional on that filter. We refined the status rule after observing false alerts on duplicate referrals, so the primary run is exploratory. The disjoint stress set below tests the frozen selection.

Each of 24 base batches contains 40 rows. Each gets 12 separate variants with 10.0% affected rows rounded to the nearest integer, minimum one. Schema changes affect the whole batch. Counts for schema apply to all rows. Shared controls prevent unequal denominators. A hit requires correct code plus an injected index. False alarms count controls with that code anywhere. A matching duplicate pair can flag both rows.

Single process on Windows-11-10.0.26300-SP0, Python 3.13.2. Time includes all checks together on each variant, excluding fit, file I/O and injection. Gemini reviews 12 random rows per batch, including preparation and request time. Visibility counts batches where sampling retained at least one target. Malformed responses count as misses and are excluded from valid controls. Serial throughput is input rows per second. CPU scenario uses USD 0.050/worker-hour. Cost per million is elapsed seconds × worker price / 3600, normalized to a million input rows. Gemini assumes free quota, includes worker waiting, excludes rate-limit pacing. Paid inference and hosting are unmeasured. Reasons are examples of alert clarity, not human ratings.

Gemini model gemini-3.1-flash-lite. Observed 7/312 requests, 0 invalid responses and 12,586 logged tokens. Missing entries mean no evidence. No simulated observations enter the table.

|Check|Method|Batch hits|Row hits|False alarms|Visible|Rows/s|USD/M|Example explanation|
|---|---|---|---|---|---|---:|---:|---|
|a. Schema change|rule|24/24 (100.0%)|960/960 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,055|0.00455|Missing or extra fields: ['descriptor']|
|a. Schema change|stat|24/24 (100.0%)|960/960 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|4,738|0.00293|Schema frequency in training = 0|
|a. Schema change|gemini|1/1 (100.0%)|12/40 (30.0%)|0/1 (0.0%)|1/1 (100.0%)|14|0.98718|The provided schema is missing the descriptor field.|
|a. Schema change|hybrid|24/24 (100.0%)|960/960 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,093|0.00449|Missing or extra fields: ['descriptor']|
|b. Numeric type|rule|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|2,971|0.00467|Coordinate must be numeric|
|b. Numeric type|stat|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|4,818|0.00288|Unseen latitude data type|
|b. Numeric type|gemini|1/1 (100.0%)|2/4 (50.0%)|0/1 (0.0%)|1/1 (100.0%)|40|0.34844|Latitude field contains string values instead of numeric types.|
|b. Numeric type|hybrid|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,106|0.00447|Coordinate must be numeric|
|c. Mixed date format|rule|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,019|0.00460|created_date needs ISO date and time|
|c. Mixed date format|stat|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|4,959|0.00280|Timestamp pattern unseen in training|
|c. Mixed date format|gemini|1/1 (100.0%)|1/4 (25.0%)|0/1 (0.0%)|1/1 (100.0%)|0|44.58071|Created date format is inconsistent with ISO 8601 standard.|
|c. Mixed date format|hybrid|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,077|0.00451|created_date needs ISO date and time|
|d. Swapped coordinates|rule|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,093|0.00449|Latitude negative and longitude positive for NYC|
|d. Swapped coordinates|stat|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|4,797|0.00290|longitude robust z score 1963.79|
|d. Swapped coordinates|gemini|1/1 (100.0%)|1/4 (25.0%)|0/1 (0.0%)|1/1 (100.0%)|0|45.59535|Latitude and longitude coordinates are swapped.|
|d. Swapped coordinates|hybrid|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,053|0.00455|Latitude negative and longitude positive for NYC|
|e. Exact duplicate|rule|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,078|0.00451|Exact row repeated|
|e. Exact duplicate|stat|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|4,993|0.00278|Key frequency exceeds training maximum of one|
|e. Exact duplicate|gemini|0/1 (0.0%)|0/4 (0.0%)|0/1 (0.0%)|1/1 (100.0%)|18|0.75580|No matched alert|
|e. Exact duplicate|hybrid|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,061|0.00454|Exact row repeated|
|f. Near duplicate|rule|24/24 (100.0%)|62/96 (64.6%)|0/24 (0.0%)|24/24 (100.0%)|2,971|0.00467|Same agency, issue and coordinates within 60s|
|f. Near duplicate|stat|24/24 (100.0%)|95/96 (99.0%)|0/24 (0.0%)|24/24 (100.0%)|4,713|0.00295|Rare space/time collision score 5.3e-08|
|f. Near duplicate|gemini|0/1 (0.0%)|0/4 (0.0%)|1/1 (100.0%)|1/1 (100.0%)|12|1.20161|No matched alert|
|f. Near duplicate|hybrid|24/24 (100.0%)|95/96 (99.0%)|0/24 (0.0%)|24/24 (100.0%)|2,985|0.00465|Rare space/time collision score 5.3e-08|
|g. Agency null spike|rule|10/24 (41.7%)|40/96 (41.7%)|0/24 (0.0%)|24/24 (100.0%)|3,098|0.00448|NYPD descriptor missing 4/19 (20% limit)|
|g. Agency null spike|stat|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|4,710|0.00295|NYPD smoothed null z=46.9|
|g. Agency null spike|gemini|—|—|0/1 (0.0%)|—|—|—|Pending|
|g. Agency null spike|hybrid|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,026|0.00459|NYPD smoothed null z=46.9|
|h. Negative duration|rule|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,075|0.00452|closed_date precedes created_date|
|h. Negative duration|stat|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|4,781|0.00291|Duration -3780s below fitted minimum 0s|
|h. Negative duration|gemini|—|—|0/1 (0.0%)|—|—|—|Pending|
|h. Negative duration|hybrid|24/24 (100.0%)|96/96 (100.0%)|0/24 (0.0%)|24/24 (100.0%)|3,011|0.00461|closed_date precedes created_date|
|i. ZIP / borough|rule|24/24 (100.0%)|96/96 (100.0%)|1/24 (4.2%)|24/24 (100.0%)|3,061|0.00454|ZIP prefix disagrees with borough map|
|i. ZIP / borough|stat|24/24 (100.0%)|95/96 (99.0%)|1/24 (4.2%)|24/24 (100.0%)|4,570|0.00304|Borough seen 0/26 for ZIP|
|i. ZIP / borough|gemini|—|—|0/1 (0.0%)|—|—|—|Pending|
|i. ZIP / borough|hybrid|24/24 (100.0%)|96/96 (100.0%)|1/24 (4.2%)|24/24 (100.0%)|3,017|0.00460|ZIP prefix disagrees with borough map|
|j. Complaint / descriptor|rule|23/24 (95.8%)|57/96 (59.4%)|0/24 (0.0%)|24/24 (100.0%)|3,155|0.00440|Descriptor keyword expects parking|
|j. Complaint / descriptor|stat|24/24 (100.0%)|96/96 (100.0%)|13/24 (54.2%)|24/24 (100.0%)|5,150|0.00270|Complaint occurs 0/45 for descriptor|
|j. Complaint / descriptor|gemini|—|—|0/1 (0.0%)|—|—|—|Pending|
|j. Complaint / descriptor|hybrid|23/24 (95.8%)|57/96 (59.4%)|0/24 (0.0%)|24/24 (100.0%)|3,048|0.00456|Descriptor keyword expects parking|
|k. Resolution / status|rule|24/24 (100.0%)|96/96 (100.0%)|1/24 (4.2%)|24/24 (100.0%)|3,311|0.00419|Resolution wording conflicts with status|
|k. Resolution / status|stat|0/24 (0.0%)|0/96 (0.0%)|0/24 (0.0%)|24/24 (100.0%)|5,044|0.00275|No matched alert|
|k. Resolution / status|gemini|—|—|0/1 (0.0%)|—|—|—|Pending|
|k. Resolution / status|hybrid|24/24 (100.0%)|96/96 (100.0%)|1/24 (4.2%)|24/24 (100.0%)|3,331|0.00417|Resolution wording conflicts with status|
|l. Personal data|rule|24/24 (100.0%)|72/96 (75.0%)|0/24 (0.0%)|24/24 (100.0%)|3,009|0.00462|Potential contact detail [redacted]|
|l. Personal data|stat|1/24 (4.2%)|1/96 (1.0%)|4/24 (16.7%)|24/24 (100.0%)|4,853|0.00286|11 unseen character trigrams, review text|
|l. Personal data|gemini|—|—|0/1 (0.0%)|—|—|—|Pending|
|l. Personal data|hybrid|24/24 (100.0%)|72/96 (75.0%)|0/24 (0.0%)|24/24 (100.0%)|3,071|0.00452|Potential contact detail [redacted]|

## End-to-end hybrid

The pipeline scanned 12,480 row appearances at 3,069 rows/s with 16.09 ms p95 per batch. It generated 311 batch-category alerts including 24 off-target or control alerts. These can include genuine secondary effects such as a contact injection altering a descriptor. Rate per million USD 0.00453. See DECISION_MATRIX_B.md for choices.

A second pass uses 12 disjoint controls with a single injected row per variant except schema. This tests sensitivity to rare errors. Most semantic corruptions are templated. A detector can miss subtle phrasing or unfamiliar names even when every dense batch fires.

|Sparse test|Batches detected|False controls|
|---|---|---|
|Schema change|12/12 (100.0%)|0/12 (0.0%)|
|Numeric type|12/12 (100.0%)|0/12 (0.0%)|
|Mixed date format|12/12 (100.0%)|0/12 (0.0%)|
|Swapped coordinates|12/12 (100.0%)|0/12 (0.0%)|
|Exact duplicate|12/12 (100.0%)|0/12 (0.0%)|
|Near duplicate|12/12 (100.0%)|1/12 (8.3%)|
|Agency null spike|12/12 (100.0%)|0/12 (0.0%)|
|Negative duration|12/12 (100.0%)|0/12 (0.0%)|
|ZIP / borough|12/12 (100.0%)|0/12 (0.0%)|
|Complaint / descriptor|6/12 (50.0%)|0/12 (0.0%)|
|Resolution / status|12/12 (100.0%)|0/12 (0.0%)|
|Personal data|9/12 (75.0%)|0/12 (0.0%)|

## Scale plan • 50 million rows a day across 120 customers

Average demand is 578.7 rows/s fleet-wide, 4.82 per customer if evenly split. At the observed scan rate the fleet needs 4.53 worker-hours/day and USD 0.226/day in allocated scan time. An always-on pair costs USD 2.40/day at the same illustrative rate. These projections omit ingestion, state, storage, failover and human review. The benchmark mixes faults evenly, unlike production. A 10× burst needs 5,787 rows/s. Replay peak loads before provisioning.

Partition by tenant and schema version. Keep mappings, reference values, retention and baselines isolated. Batch by row count or a two-second timer. At average tenant traffic a full batch needs about 8.3 seconds, so the timer matters. Measure queueing and sink latency separately. The local p95 covers scanning only.

Stop a partition on broken schema. Isolate invalid timestamps, coordinates and exact duplicates. Do not delete a likely repeat complaint automatically. Hold suspicious free text out of exports. Send one incident per customer, check and time window with affected counts, redacted evidence and links to quarantined records. Treat sparse semantic and contact misses as review risks. Monitor complaint mix and false alarms by agency. Fit null baselines on reviewed historical feeds including legitimate missingness before deployment.

Keep bounded per-tenant key and location indexes across batches with expiry, idempotent writes and replayable checkpoints. Current near-duplicate lookup is quadratic in a hot bucket and batch-local. Use time-indexed windows at scale. Shadow-test new schema versions. LLM review stays outside the blocking path, with sanitized sampling, daily spend caps and a queue for human decisions during outages. At 12 samples per 40 rows, direct review of every batch would require 1,250,000 requests/day. Never extrapolate unlimited free API capacity.
