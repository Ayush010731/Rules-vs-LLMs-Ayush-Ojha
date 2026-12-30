"""Amounts in INR. Decimal throughout, rounding only at statutory boundaries."""

import json
from decimal import Decimal as D
from .fixtures import DATA, YEARS

FLAGS = {"health": "family_senior", "parents": "parent_senior", "interest": "limited"}
BOOL = {"resident", "metro", *FLAGS.values()}
MONEY = {"salary", "basic", "hra", "rent", "health", "parents", "interest", "c", "nps"}
COMPILED = {
    y: json.loads((DATA / "shared.json").read_text())
    | json.loads((DATA / f"{y}.json").read_text())
    for y in YEARS
}


def validate(p, year):
    if year not in YEARS or not isinstance(p, dict):
        raise ValueError("Provide FY 2024-25 or 2025-26 and a profile.")
    for k, v in p.items():
        if k in BOOL and type(v) is bool:
            continue
        if k in MONEY | {"age"} and type(v) is int and 0 <= v <= 10**12:
            continue
        raise ValueError(f"Check field or value: {k}")
    required = {"salary", "age", "resident"} | {
        flag for k, flag in FLAGS.items() if p.get(k)
    }
    if p.get("hra") or p.get("rent"):
        required.update(["hra", "rent", "basic", "metro"])
    if required - p.keys():
        raise ValueError("Please specify " + ", ".join(sorted(required - p.keys())))
    if not 1 <= p["age"] <= 120:
        raise ValueError("What is your age at FY end?")
    if p.get("basic", 0) + p.get("hra", 0) > p["salary"] or (
        p.get("hra") and not p.get("basic")
    ):
        raise ValueError("Check qualifying basic, HRA and gross salary.")
    if p.get("health") and p["age"] >= 60 and p["resident"] and not p["family_senior"]:
        raise ValueError("Confirm senior status of insured family including yourself.")


def hand(year):
    rules = dict(
        old=[[250000, 5], [500000, 20], [1000000, 30]],
        senior=[[60, 300000], [80, 500000]],
        standard=[50000, 75000],
        hra=[10, 40, 50],
        old_rebate=[500000, 12500],
        caps=dict(
            c=150000,
            nps=50000,
            health=[25000, 50000],
            parents=[25000, 50000],
            interest=[200000, 30000],
        ),
        surcharge=[[5000000, 10], [10000000, 15], [20000000, 25], [50000000, 37]],
        new_max=25,
        cess=4,
    )
    if year == "2024-25":
        return rules | dict(
            new=[
                [300000, 5],
                [700000, 10],
                [1000000, 15],
                [1200000, 20],
                [1500000, 30],
            ],
            rebate=[700000, 25000],
        )
    return rules | dict(
        new=[
            [400000, 5],
            [800000, 10],
            [1200000, 15],
            [1600000, 20],
            [2000000, 25],
            [2400000, 30],
        ],
        rebate=[1200000, 60000],
    )


def rounded(x):
    return 10 * ((int(x) + 5) // 10)


def slabs(x, bands):
    rows = []
    for i, (floor, rate) in enumerate(bands):
        ceiling = bands[i + 1][0] if i + 1 < len(bands) else x
        amount = max(0, min(x, ceiling) - floor)
        if amount:
            rows.append([floor, amount, rate, D(amount) * rate / 100])
    return sum((r[3] for r in rows), D(0)), rows


def assess(p, r, new, year):
    balance = D(p["salary"])
    trace = {"gross s15": balance}
    bands = [pair[:] for pair in r["new" if new else "old"]]
    if not new:
        for age, limit in r["senior"]:
            if p["resident"] and p["age"] >= age:
                bands[0][0] = limit
        basis = D(p.get("basic", 0))
        tests = [
            p.get("hra", 0),
            max(0, p.get("rent", 0) - basis * r["hra"][0] / 100),
            basis * r["hra"][1 + int(p.get("metro", False))] / 100,
        ]
        trace["s10(13A) Rule 2A candidates"] = tests
        trace["HRA exempt"] = min(tests)
        balance -= min(tests)
    else:
        trace["s115BAC(2) old-only deductions"] = 0
    standard = min(balance, r["standard"][new])
    trace["s16(ia)"] = standard
    balance -= standard
    if not new:
        for key, section in [
            ("interest", "24(b)/71(3A)"),
            ("c", "80C/80CCE"),
            ("nps", "80CCD(1B)"),
            ("health", "80D family"),
            ("parents", "80D parents"),
        ]:
            cap = r["caps"][key]
            if key in FLAGS:
                cap = cap[p.get(FLAGS[key], False)]
            allowed = min(balance, p.get(key, 0), cap)
            trace["s" + section] = allowed
            balance -= allowed
    x = rounded(balance)
    trace["s288A before, after"] = [balance, x]
    tax, rows = slabs(x, bands)
    section = (
        ("s115BAC(1A) " + ("(ii)" if year == YEARS[0] else "(iii)"))
        if new
        else "First Schedule I A"
    )
    trace[section + " floor, slice, %, tax"] = rows
    limit, cap = r["rebate" if new else "old_rebate"]
    rebate = 0
    if p["resident"]:
        if x <= limit:
            rebate = min(tax, cap)
        elif new:
            rebate = max(0, tax - (x - limit))
    net = tax - rebate
    trace["s87A"] = rebate
    threshold = rate = previous = 0
    for boundary, pct in r["surcharge"]:
        if x > boundary and (not new or pct <= r["new_max"]):
            threshold, previous, rate = boundary, rate, pct
    surcharge = net * rate / 100
    relief = D(0)
    if rate:
        reference = slabs(threshold, bands)[0] * (100 + previous) / 100
        relief = max(0, net + surcharge - reference - (x - threshold))
        trace["FA s2 boundary, tax incl prior surcharge, excess"] = [
            threshold,
            reference,
            x - threshold,
        ]
    total = net + surcharge - relief
    cess = total * r["cess"] / 100
    trace.update(
        {
            "slab tax": tax,
            "FA s2 surcharge %, amount": [rate, surcharge],
            "FA s2 marginal relief": relief,
            "FA s2 HEC": cess,
            "s288B before": total + cess,
        }
    )
    return dict(taxable=x, payable=rounded(total + cess), trace=trace)


def summary(old, new):
    diff = old - new
    return dict(
        choice="tie" if not diff else "new" if diff > 0 else "old",
        savings=abs(diff),
        why=f"Old ₹{old:,} vs new ₹{new:,} after deductions, rebate, surcharge and cess. "
        + (
            "Equal liability."
            if not diff
            else f"Choose the lower tax to save ₹{abs(diff):,}."
        ),
    )


def calculate(p, year, mode="hand"):
    validate(p, year)
    if mode == "query":
        from .gemini import query

        return query(p, year)
    if mode not in ("hand", "compiled"):
        raise ValueError("Unknown mode")
    r = hand(year) if mode == "hand" else COMPILED[year]
    old, new = [assess(p, r, n, year) for n in (False, True)]
    return dict(year=year, old=old, new=new, **summary(old["payable"], new["payable"]))
