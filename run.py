"""Run from repository root. No pip dependencies."""

import argparse, csv, json, os, statistics, sys, time, unittest
from pathlib import Path
from project_a.engine import calculate, DATA, YEARS, COMPILED, hand
from project_a.test_engine import corpus
from project_a.parser import parse
from project_a import gemini
from hashlib import sha256

ROWS = [json.loads(line) for line in (DATA / "cases.jsonl").read_text().splitlines()]
TARGET = "T0013"
LOG = DATA / "live.jsonl"


def pair(out):
    return [out[k]["payable"] for k in ("old", "new")] if "error" not in out else None


def verify_official():
    path = DATA / "official.csv"
    header = [
        "id",
        "AY",
        "annual_gross",
        "old_taxable",
        "new_taxable",
        "official_old",
        "official_new",
        "date_and_evidence",
    ]
    if not path.exists():
        with path.open("w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(header)
            for row in ROWS[:30]:
                gross = row["profile"]["salary"]
                writer.writerow(
                    [
                        row["id"],
                        "2025-26",
                        gross,
                        gross - 50000,
                        gross - 75000,
                        "",
                        "",
                        "",
                    ]
                )
    checked = 0
    mismatches = []
    with path.open(newline="") as file:
        records = list(csv.DictReader(file))
        assert len(records) == 30
        for r, row in zip(records, ROWS):
            gross = row["profile"]["salary"]
            assert [r[k] for k in header[:5]] == [
                row["id"],
                "2025-26",
                str(gross),
                str(gross - 50000),
                str(gross - 75000),
            ]
            if all(r[k].strip() for k in header[5:]):
                checked += 1
                if [int(r[k]) for k in header[5:7]] != row["expected"][YEARS[0]]:
                    mismatches.append(r["id"])
    return checked, mismatches


def live(limit):
    name = gemini.model()
    seen = (
        {json.loads(s)["key"] for s in LOG.read_text().splitlines()}
        if LOG.exists()
        else set()
    )
    # Cover both years and the repeat probe even with a small daily allowance.
    for row in sorted(ROWS, key=lambda item: item["id"] != TARGET):
        for y in YEARS:
            for rep in range(10 if row["id"] == TARGET else 1):
                key = identity(y, row, rep, name)
                if key in seen:
                    continue
                if limit <= 0:
                    return
                result = calculate(row["profile"], y, "query")
                with LOG.open("a") as f:
                    f.write(
                        json.dumps(
                            dict(key=key, year=y, id=row["id"], rep=rep, result=result)
                        )
                        + "\n"
                    )
                print(y, row["id"], rep, flush=True)
                limit -= 1
                if limit:
                    time.sleep(float(os.getenv("GEMINI_DELAY", "12")))


def identity(y, row, rep, name):
    content = [gemini.rules(y), gemini.PROMPT, name, row["id"], row["profile"], rep]
    return sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def stats(ms):
    return f"{statistics.median(ms):.4f} / {sorted(ms)[(95*len(ms)-1)//100]:.4f}"


def benchmark():
    checked, mismatches = verify_official()
    data = []
    table = []
    change = []
    evidence = {}
    for mode in ("hand", "compiled"):
        for y in YEARS:
            ms = []
            good = 0
            for row in ROWS:
                start = time.perf_counter_ns()
                out = calculate(row["profile"], y, mode)
                ms.append((time.perf_counter_ns() - start) / 1e6)
                good += pair(out) == row["expected"][y]
            p = next(r["profile"] for r in ROWS if r["id"] == TARGET)
            repeats = [pair(calculate(p, y, mode)) for _ in range(10)]
            data.append(dict(mode=mode, year=y, ms=ms, repeats=repeats, correct=good))
            evidence[mode, y] = f"{good}/{len(ROWS)}"
            table.append(
                f"|{mode}|{y}|{good}/{len(ROWS)}|{repeats.count(repeats[0])}/10 {repeats[0]}|{stats(ms)}|$0|Clause ledger|"
            )
        stale = sum(
            pair(calculate(r["profile"], YEARS[0], mode)) != r["expected"][YEARS[1]]
            for r in ROWS
        )
        start = time.perf_counter_ns()
        if mode == "compiled":
            policy = json.loads((DATA / "shared.json").read_text()) | json.loads(
                (DATA / "2025-26.json").read_text()
            )
            assert policy == COMPILED[YEARS[1]]
        else:
            policy = hand(YEARS[1])
        installed = (time.perf_counter_ns() - start) / 1e6
        failed = sum(
            pair(calculate(r["profile"], YEARS[1], mode)) != r["expected"][YEARS[1]]
            for r in ROWS
        )
        elapsed = (time.perf_counter_ns() - start) / 1e6
        change.append(f"|{mode}|{installed:.4f}|{elapsed:.3f}|{stale}|{failed}|")
    logs = [json.loads(s) for s in LOG.read_text().splitlines()] if LOG.exists() else []
    names = {entry["result"]["meta"]["model"] for entry in logs}
    for name in sorted(names) or ["pending"]:
        for y in YEARS:
            indexed = {e["key"]: e["result"] for e in logs if e["year"] == y}
            inputs = [
                (r, indexed[identity(y, r, 0, name)])
                for r in ROWS
                if identity(y, r, 0, name) in indexed
            ]
            if not inputs:
                table.append(f"|query {name}|{y}|not measured|—|—|—|unverified|")
                continue
            good = sum(pair(o) == r["expected"][y] for r, o in inputs)
            invalid = sum(pair(o) is None for r, o in inputs)
            rpt = [
                pair(indexed[identity(y, r, i, name)])
                for r, _ in inputs
                if r["id"] == TARGET
                for i in range(10)
                if identity(y, r, i, name) in indexed
            ]
            times = [o["meta"]["ms"] for _, o in inputs]
            tokens = sum(
                o["meta"]["tokens"].get("totalTokenCount", 0) for _, o in inputs
            )
            repeat = (
                f"{rpt.count(rpt[0])}/{len(rpt)} {rpt[0]}"
                if rpt and None not in rpt
                else "incomplete"
            )
            table.append(
                f"|query {name}|{y}|{good}/{len(inputs)}, {invalid} invalid, {len(inputs)-good-invalid} silent|{repeat}|{stats(times)}|$0 within free quota, {tokens*1000/len(inputs):.0f} tokens/1k|unverified|"
            )
    start = time.perf_counter_ns()
    gemini.rules(YEARS[1])
    read = (time.perf_counter_ns() - start) / 1e6
    change.append(
        f"|query (load text only)|{read:.4f}|see live coverage above|unmeasured|see query rows|"
    )
    (DATA / "timings.json").write_text(json.dumps(data, indent=1))
    total = len(list(corpus()))
    ask = sum(e is None for _, e in corpus())
    report = f"""# Project A • Salary tax experiment

## Evidence
Official calculator checks with evidence **{checked}/30**. Mismatches {mismatches}. Unfilled rows are pending. Internal exactness uses an independent cumulative-rate oracle, not official certification.
The parser returned all {total-ask} labelled profiles exactly and requested clarification on {ask}/{ask} ambiguous examples. This is a curated regression set, not an estimate for unseen language.

|Engine|FY|Both totals exact|Same pair as first on T0013, [old,new]|Median / p95 ms|Marginal API cost per 1,000|Audit|
|---|---|---|---|---|---|---|
{chr(10).join(table)}

One pass over {len(ROWS)} profiles per FY locally. T0013 is ₹13 lakh gross. Ten separate repeat calls per measured engine and year. Timings exclude UI and text parsing. See data/timings.json in project_a. Query uses Gemini network time including response decoding, no cache for repeats. A missing query row means no evidence. Partial rows use only observed first attempts. No hosting cost or paid-tier extrapolation. Model traces are claims until reconciled. Offline modes share arithmetic, so agreement between them is not independent evidence.

## Task 5 • Budget replay
FY 2025-26 changes the new schedule and s87A. At ₹13 lakh gross the new amount moves from ₹{ROWS[12]['expected'][YEARS[0]][1]:,} to ₹{ROWS[12]['expected'][YEARS[1]][1]:,}. Old logic stays fixed.

|Path|Load ms|Load + regression ms|Silent wrong pairs with stale FY|Wrong after switch|
|---|---|---|---|---|
{chr(10).join(change)}

Deliberate wrong-year replay simulates stale policy routing. Those calls succeeded with incorrect tax, especially near ₹12 lakh taxable. No exceptions in local replay. Hand changed a policy branch. Compiled changed a versioned table. Query changed the supplied text. These are measured machine times for applying existing artifacts. Human editing, review and original LLM compilation were not timed. No inference about live failure rates without live observations.

## Final design • 100,000 users
Use a **rule** parser with field-level validation and confirmation. It abstained on all {ask} labelled unclear cases. Keep a structured form for unsupported wording. Only trial an **LLM** extractor behind confirmation once held-out data shows fewer unnecessary questions without increased wrong fields. Keep personal details out of the model benchmark.

Ship the **hand rules** for calculation, recommendation and clause ledger. Both local paths achieved {evidence['hand',YEARS[1]]} in the new year. The hand path has no model dependency or compilation approval step. The local timings measure one process, not production capacity. Use stateless replicas, load tests, immutable year routing and aggregate metrics. Keep **hybrid** compilation as an offline second policy draft. It cannot establish its own correctness. Avoid query-time LLM tax because correctness and trace reliability remain unproven at full scale.

Before release, complete official checks, resolve mismatches and obtain tax-domain review. For each Budget pin the Act and FY, add boundary cases before changing rules, diff compiled tables against independently reviewed rates, run both years, and block incorrect or unknown versions. Shadow the release on synthetic samples, canary by FY, record policy version with each response and roll back on discrepancies.
"""
    Path("RESULTS_A.md").write_text(report, encoding="utf8")
    Path("DECISION_MATRIX.md").write_text(
        f"""# Project A decisions

|Component|Type|Evidence and decision|
|---|---|---|
|Input and clarification|Rule|{total-ask} exact profiles and {ask} correct abstentions on curated cases. Confirm unsupported phrasing.|
|Eligibility, relief and rounding|Rule|{evidence['hand',YEARS[1]]} exact pairs FY 2025-26, no API cost.|
|Recommendation and explanation|Rule|Both regime totals checked across {len(ROWS)} profiles per year. Trace reconciled in tests.|
|Policy drafting|Hybrid|LLM-generated tables plus deterministic evaluator, {evidence['compiled',YEARS[1]]} pairs. Independent human approval pending.|
|Query experiment|LLM|See observed coverage in RESULTS_A. Require full exactness and trace checks before considering release.|
|Release gate|Rule|Stale FY produced {stale} silent differences. Official checks {checked}/30.|
""",
        encoding="utf8",
    )
    print(report.split("## Final")[0])
    if mismatches:
        raise SystemExit("Resolve official discrepancies before release.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    cli = argparse.ArgumentParser()
    cli.add_argument(
        "--live", type=int, default=0, help="maximum additional Gemini calls"
    )
    cli.add_argument("--compile", choices=YEARS)
    cli.add_argument("--serve", action="store_true")
    args = cli.parse_args()
    if args.serve:
        from project_a.service import serve

        serve()
    elif args.compile:
        gemini.compile_candidate(args.compile)
    else:
        suite = unittest.defaultTestLoader.loadTestsFromName("project_a.test_engine")
        if not unittest.TextTestRunner().run(suite).wasSuccessful():
            sys.exit(1)
        if args.live:
            try:
                live(args.live)
            finally:
                benchmark()
        else:
            benchmark()
