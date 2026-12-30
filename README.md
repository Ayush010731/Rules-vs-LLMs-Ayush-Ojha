# Rules vs LLMs | Ayush Ojha

Run both experiments with Python 3.10+ from the repository root.

```sh
python run_all.py
```

This executes both test suites and regenerates the reports, decision matrix and dashboard offline. Live Gemini measurements are replayed only when matching logs exist. Times vary by machine. See the reports for coverage and unresolved checks.

| Experiment | Guide | Evidence |
|---|---|---|
| Indian salary tax | [Project A](README_A.md) | [Results A](RESULTS_A.md) |
| NYC 311 data quality | [Project B](README_B.md) | [Results B](RESULTS_B.md) |

[Decision matrix](DECISION_MATRIX.md) · [AI usage](AI_USAGE.md) · [Tax sources](SOURCES.md)

Run `python run.py --serve` for the tax demo. Open Dashboard_B.html locally for the data quality dashboard.
