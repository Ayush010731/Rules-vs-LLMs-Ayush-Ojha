# Project B • NYC 311 quality checks

## Start here

Extract this archive. Open the folder containing run_b.py in VS Code. Python 3.10+ is sufficient. The included snapshot and report work without internet. Open Dashboard_B.html in your browser or run the following in PowerShell to measure performance on your own machine.

```powershell
python run_b.py
```

This runs the tests, tunes the hybrid, evaluates the primary and sparse sets and regenerates RESULTS_B.md, DECISION_MATRIX_B.md, Dashboard_B.html and data files. The dashboard is a standalone view. Reload it after rerunning. Timings and derived costs vary by machine. Use the laptop output for submission. One example computation for a different assumed worker price and rate is below.

```powershell
python run_b.py --rate 0.05 --hourly 0.10
```

## Live Gemini review

Use your free-tier project and synthetic benchmark variants only. See RESULTS_B.md for the number of valid and invalid responses. First run a single 13-request block (one control plus all 12 faults). The prompt asks for the API key privately if GEMINI_API_KEY is unset. The pasted key remains hidden. No need to set a permanent variable.

```powershell
python run_b.py --live 13
```

The default model ID is gemini-3.1-flash-lite. You can set GEMINI_MODEL in the current environment if needed. The runner pauses 12 seconds between requests by default. GEMINI_DELAY controls that interval. Temporary 502/503/504 errors retry with backoff. A quota or persistent error pauses collection. Rerun to resume. The following caps additional calls at 312 and skips matching saved observations. A complete default run needs 312 successful responses, potentially across days. Invalid model answers count as observations. Never discard them to improve accuracy.

```powershell
python run_b.py --live 312
```

Responses are keyed by model, prompt, batch and variant in project_b/data/reviews_v2.jsonl. The variant identifier is local and is never sent as a label. Replay uses the same model environment and rate. Keep the file for audit after checking it for sensitive outputs. Do not commit keys or environment files. The program sends only benchmark samples to Gemini. Request IDs are replaced, coordinates are coarsened and uncommon free text is withheld. Repeated templates and artificial contact strings remain. Withholding can reduce recall. Real confidential customer data requires separate privacy review. No Gemini result is invented or assumed. A nonzero sample hit rate alone does not justify using an LLM in production.

## Reproduce or inspect

- python -m project_b.audit runs a sample timeline audit. python -m project_b.audit batch.json accepts a JSON array using the twelve keys from project_b/fetch.py. Use ISO local timestamp strings, ZIP and ID strings, numeric coordinates and text fields. Indices start at zero.
- project_b/batches.py creates a fresh variant from the same clean base for each fault. The controlled rate is the changed-row fraction except for schema changes. Use inject(rows, code, rate, seed) with a representative batch. Agency nulls target the largest agency. The code rejects impossible rates. Its truth set never enters a detector.
- project_b/detectors.py fits reference frequencies, median absolute deviations, duration bounds and trigram counts. The rule path also uses repeated training contacts to suppress routine public text. The ZIP prefix mapping and complaint keyword rules are coarse NYC-specific heuristics based on the source. Statistical checks are frequency or distribution tests, not a trained neural model.
- project_b/benchmark.py separates reference fitting, policy choice and evaluation. The hybrid runs one selected check per problem. Per-method throughput times the entire selected scan on problem-specific batches. The annual profile, detailed primary observations, policy scores, sparse results and summary are in project_b/data/metrics.json and observations.jsonl. Use RESULTS_B.md for metrics, examples, limitations and the scale design.
- The snapshot uses the [NYC Open Data 311 dataset](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2020-to-Present/erm2-nwe9/data) only. Files 01 to 12 contain monthly projections. File 00 contains annual counts, 13 counts negative durations and 14 shows examples. To deliberately replace the snapshot in a separate working copy, run python -m project_b.fetch then python run_b.py. The public dataset can change. Use the packaged snapshot for reproduction.
- Rule accuracy on injected variants is not a population estimate. Changing an agency's null baseline, a genuine ZIP exception or a rare but legitimate descriptor can change alert rates. Test before promotion. For a live interview demonstrate mismatched complaint wording, inspect false controls, switch the dashboard to single-fault mode, and explain why batch detection is higher than row recall.
