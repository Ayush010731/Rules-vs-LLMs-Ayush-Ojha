# AI usage • Project A

OpenAI Codex drafted the Python application, tests, fixture generator, policy tables, local UI and documentation. It consulted Income Tax Department material and used a separate cumulative formula for expected values. Hand means policy expressed directly in the application code. AI assisted in writing that code too. The compiled approach uses Codex-produced JSON and an interpreter. Automated checks do not replace the candidate's clause review.

One real mistake occurred when Codex generated a self-occupied loan fixture for the higher limit but omitted the eligibility flag. The first validation run raised “Please specify limited”. The case generator now sets limited=False explicitly for qualifying interest. The invalid-input test verifies that a missing flag still fails. This avoids silently assuming a higher deduction.

Gemini was used for query-time comparison. See RESULTS_A.md for recorded runs and official check coverage. Mock responses are excluded from benchmark scores.

<!-- PROJECT B -->
## Project B

OpenAI Codex assisted with NYC Open Data queries, the benchmark, detector logic, tests, reports and HTML. An early status rule treated “the original complaint is still open” in a closed duplicate referral as a contradiction. It repeatedly flagged the primary controls. Sampling the flagged resolution templates exposed the referent error. The revised check excludes references to the original complaint. A regression test contrasts that case with an open current request. Because primary controls informed the revision, a disjoint sparse check is reported separately.

Gemini is an optional blind sample reviewer. Count only actual logged responses in the report. Mock HTTP responses test parsing and retry logic only.
