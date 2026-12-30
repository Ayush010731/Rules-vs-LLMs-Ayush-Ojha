# Project A decisions

|Component|Type|Evidence and decision|
|---|---|---|
|Input and clarification|Rule|25 exact profiles and 26 correct abstentions on curated cases. Confirm unsupported phrasing.|
|Eligibility, relief and rounding|Rule|429/429 exact pairs FY 2025-26, no API cost.|
|Recommendation and explanation|Rule|Both regime totals checked across 429 profiles per year. Trace reconciled in tests.|
|Policy drafting|Hybrid|LLM-generated tables plus deterministic evaluator, 429/429 pairs. Independent human approval pending.|
|Query experiment|LLM|See observed coverage in RESULTS_A. Require full exactness and trace checks before considering release.|
|Release gate|Rule|Stale FY produced 335 silent differences. Official checks 0/30.|

<!-- PROJECT B -->
## Project B decisions

Training and calibration are separate. The score averages batch and row recall, then subtracts twice the control false-alarm rate. Ties favor the rule. Gemini is a challenger until full comparable evidence is reviewed.

|Check|Selected|Rule score|Stat score|Test rows caught|False controls|
|---|---|---:|---:|---|---|
|Schema change|rule|1.000|1.000|960/960|0/24|
|Numeric type|rule|1.000|1.000|96/96|0/24|
|Mixed date format|rule|1.000|1.000|96/96|0/24|
|Swapped coordinates|rule|1.000|1.000|96/96|0/24|
|Exact duplicate|rule|1.000|1.000|96/96|0/24|
|Near duplicate|stat|0.802|1.000|95/96|0/24|
|Agency null spike|stat|0.250|1.000|96/96|0/24|
|Negative duration|rule|1.000|1.000|96/96|0/24|
|ZIP / borough|rule|0.833|0.823|96/96|1/24|
|Complaint / descriptor|rule|0.760|0.500|57/96|0/24|
|Resolution / status|rule|1.000|0.000|96/96|1/24|
|Personal data|rule|0.708|-0.333|72/96|0/24|

Sampled Gemini review is an optional asynchronous LLM experiment. The production composition is hybrid (rules and statistical tests). Rule-based routing quarantines schema and impossible dates. Review uncertain semantics in aggregate.
