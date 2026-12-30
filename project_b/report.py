"""Build the human-readable evidence and standalone HTML view."""

import json, html
from pathlib import Path
from .batches import LABELS, DATA
from .benchmark import score


def fraction(a, b):
    return f"{a}/{b} ({a/b:.1%})" if b else "—"


def render(x, price):
    p = x["profile"]
    s = x["summary"]
    n = x["batches"]
    size = x["size"]
    live = x["live"]
    methods = x["methods"]
    total = n * len(LABELS)
    speed = s["speed"]
    rate = 50000000 / 86400
    sample = p["example"]
    doc = [f"""# Project B • NYC 311 data quality

**{s['detected']}/{total} corrupted batches localized**, with at least one correct row and category. The selected pipeline raised at least one alert on **{s['false']}/{n} controls**. Inspect row coverage before using a detector to block reporting.

## 2023 source profile

[NYC Open Data · erm2-nwe9](https://data.cityofnewyork.us/resource/erm2-nwe9.csv) returned {p['total']:,} creations from Jan 1 inclusive to Jan 1, 2024 exclusive. Server aggregates cover the full year. Local analysis uses {p['sample']:,} projected rows, the first 1,500 on the 15th of each month by creation time and key. This overweights early hours. Examples are request keys. Missing values measure completeness and do not prove a defect.

|Field or issue|Annual nulls or violations|Sample count|Example keys|
|---|---:|---:|---|
"""]
    for field, (a, b, ids) in p["table"].items():
        doc.append(f"|{field}|{a:,}|{b:,}|{', '.join(ids)}|\n")
    for field, (b, ids) in p["other"].items():
        doc.append(f"|{field}|not queried|{b}|{', '.join(ids)}|\n")
    doc.append(f"""
Reversed dates use examples from a separate full-year query. Request {sample['unique_key']} was created {sample['created_date']} but closed {sample['closed_date']}. Quarantine negative durations before computing service times. Closed tickets without dates need reconciliation. Contact matches include public service numbers. Never assume every hit is private data.

## Experiment

Eligible rows by split were {x['splits']} for Jan–Apr fitting, May–Aug selection and Sep–Dec testing. Controls use complete closed records with unique keys, plausible coordinates and nonnegative durations. This is a proxy for clean data. Semantic noise can remain. Results are conditional on that filter. We refined the status rule after observing false alerts on duplicate referrals, so the primary run is exploratory. The disjoint stress set below tests the frozen selection.

Each of {n} base batches contains {size} rows. Each gets 12 separate variants with {x['rate']:.1%} affected rows rounded to the nearest integer, minimum one. Schema changes affect the whole batch. Counts for schema apply to all rows. Shared controls prevent unequal denominators. A hit requires correct code plus an injected index. False alarms count controls with that code anywhere. A matching duplicate pair can flag both rows.

Single process on {x['machine']}, Python {x['python']}. Time includes all checks together on each variant, excluding fit, file I/O and injection. Gemini reviews 12 random rows per batch, including preparation and request time. Visibility counts batches where sampling retained at least one target. Malformed responses count as misses and are excluded from valid controls. Serial throughput is input rows per second. CPU scenario uses USD {price:.3f}/worker-hour. Cost per million is elapsed seconds × worker price / 3600, normalized to a million input rows. Gemini assumes free quota, includes worker waiting, excludes rate-limit pacing. Paid inference and hosting are unmeasured. Reasons are examples of alert clarity, not human ratings.

Gemini model {live['model']}. Observed {live['calls']}/{n*13} requests, {live['invalid']} invalid responses and {live['tokens']:,} logged tokens. Missing entries mean no evidence. No simulated observations enter the table.

|Check|Method|Batch hits|Row hits|False alarms|Visible|Rows/s|USD/M|Example explanation|
|---|---|---|---|---|---|---:|---:|---|
""")
    matrix = [
        "## Project B decisions\n\nTraining and calibration are separate. The score averages batch and row recall, then subtracts twice the control false-alarm rate. Ties favor the rule. Gemini is a challenger until full comparable evidence is reviewed.\n\n|Check|Selected|Rule score|Stat score|Test rows caught|False controls|\n|---|---|---:|---:|---|---|\n"
    ]
    for c, title in LABELS.items():
        for name in ["rule", "stat", "gemini", "hybrid"]:
            r = methods[name][c]
            why = (
                (r["reason"] or ("No matched alert" if r["n"] else "Pending"))
                .replace("|", "/")
                .replace("\n", " ")
            )
            perf = (
                f"{r['speed']:,.0f}|{price*1e6/3600/r['speed']:.5f}"
                if r["speed"]
                else "—|—"
            )
            doc.append(
                f"|{c}. {title}|{name}|{fraction(r['detected'],r['n'])}|{fraction(r['matched'],r['targets'])}|{fraction(r['false'],r['controls'])}|{fraction(r['visible'],r['n'])}|{perf}|{why}|\n"
            )
        rule, stat = [score(x["tuning"][k][c]) for k in ("rule", "stat")]
        matrix.append(
            f"|{title}|{x['policy'][c]}|{rule:.3f}|{stat:.3f}|{r['matched']}/{r['targets']}|{r['false']}/{r['controls']}|\n"
        )
    matrix.append(
        "\nSampled Gemini review is an optional asynchronous LLM experiment. The production composition is hybrid (rules and statistical tests). Rule-based routing quarantines schema and impossible dates. Review uncertain semantics in aggregate.\n"
    )
    doc.append(f"""
## End-to-end hybrid

The pipeline scanned {n*13*size:,} row appearances at {speed:,.0f} rows/s with {1000*s['p95']:.2f} ms p95 per batch. It generated {s['alarms']} batch-category alerts including {s['extra']} off-target or control alerts. These can include genuine secondary effects such as a contact injection altering a descriptor. Rate per million USD {price*1e6/3600/speed:.5f}. See DECISION_MATRIX_B.md for choices.

A second pass uses 12 disjoint controls with a single injected row per variant except schema. This tests sensitivity to rare errors. Most semantic corruptions are templated. A detector can miss subtle phrasing or unfamiliar names even when every dense batch fires.

|Sparse test|Batches detected|False controls|
|---|---|---|
""")
    for c, r in x["sparse"].items():
        doc.append(
            f"|{LABELS[c]}|{fraction(r['detected'],r['n'])}|{fraction(r['false'],r['controls'])}|\n"
        )
    doc.append(f"""
## Scale plan • 50 million rows a day across 120 customers

Average demand is {rate:.1f} rows/s fleet-wide, {rate/120:.2f} per customer if evenly split. At the observed scan rate the fleet needs {50000000/speed/3600:.2f} worker-hours/day and USD {50000000/speed/3600*price:.3f}/day in allocated scan time. An always-on pair costs USD {48*price:.2f}/day at the same illustrative rate. These projections omit ingestion, state, storage, failover and human review. The benchmark mixes faults evenly, unlike production. A 10× burst needs {rate*10:,.0f} rows/s. Replay peak loads before provisioning.

Partition by tenant and schema version. Keep mappings, reference values, retention and baselines isolated. Batch by row count or a two-second timer. At average tenant traffic a full batch needs about {size*120/rate:.1f} seconds, so the timer matters. Measure queueing and sink latency separately. The local p95 covers scanning only.

Stop a partition on broken schema. Isolate invalid timestamps, coordinates and exact duplicates. Do not delete a likely repeat complaint automatically. Hold suspicious free text out of exports. Send one incident per customer, check and time window with affected counts, redacted evidence and links to quarantined records. Treat sparse semantic and contact misses as review risks. Monitor complaint mix and false alarms by agency. Fit null baselines on reviewed historical feeds including legitimate missingness before deployment.

Keep bounded per-tenant key and location indexes across batches with expiry, idempotent writes and replayable checkpoints. Current near-duplicate lookup is quadratic in a hot bucket and batch-local. Use time-indexed windows at scale. Shadow-test new schema versions. LLM review stays outside the blocking path, with sanitized sampling, daily spend caps and a queue for human decisions during outages. At 12 samples per {size} rows, direct review of every batch would require {50000000/size:,.0f} requests/day. Never extrapolate unlimited free API capacity.
""")
    Path("RESULTS_B.md").write_text("".join(doc), encoding="utf8")
    Path("DECISION_MATRIX_B.md").write_text("".join(matrix), encoding="utf8")
    template = Path(__file__).with_name("view.html").read_text(encoding="utf8")
    Path("Dashboard_B.html").write_text(
        template.replace(
            "/*PAYLOAD*/", json.dumps([x, LABELS, price]).replace("<", r"\u003c")
        ),
        encoding="utf8",
    )
