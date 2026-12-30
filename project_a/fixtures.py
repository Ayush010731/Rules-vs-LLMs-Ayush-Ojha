"""Independent reference using cumulative tax at each band floor and Fraction."""

from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path

DATA = Path(__file__).with_name("data")
YEARS = ("2024-25", "2025-26")


def ten(n):
    return (int(n) + 5) // 10 * 10


def reference(p, year, new):
    age = p["age"] if p["resident"] else 0
    gross = p["salary"]
    if new:
        x = ten(max(0, gross - 75000))
    else:
        basis = p.get("basic", 0)
        hra = max(
            0,
            min(
                p.get("hra", 0),
                p.get("rent", 0) - F(basis, 10),
                F(basis * (5 if p.get("metro") else 4), 10),
            ),
        )
        deductions = sum(
            min(p.get(k, 0), cap)
            for k, cap in [
                ("c", 150000),
                ("nps", 50000),
                ("health", 50000 if p.get("family_senior") else 25000),
                ("parents", 50000 if p.get("parent_senior") else 25000),
                ("interest", 30000 if p.get("limited") else 200000),
            ]
        )
        x = ten(max(0, gross - hra - 50000 - deductions))

    def base(i):
        if not new:
            first = 0 if age >= 80 else 10000 if age >= 60 else 12500
            return max(
                0,
                first + F(i - 500000, 20),
                first + F(i - 500000, 5),
                first + 100000 + F(3 * (i - 1000000), 10),
            )
        if year == YEARS[0]:
            bands = [
                (3, 0, 5),
                (7, 20000, 10),
                (10, 50000, 15),
                (12, 80000, 20),
                (15, 140000, 30),
            ]
        else:
            bands = [
                (4, 0, 5),
                (8, 20000, 10),
                (12, 60000, 15),
                (16, 120000, 20),
                (20, 200000, 25),
                (24, 300000, 30),
            ]
        return max(
            [0]
            + [offset + F((i - lakh * 100000) * r, 100) for lakh, offset, r in bands]
        )

    tax = base(x)
    if p["resident"]:
        if new:
            tax = min(tax, max(0, x - (700000 if year == YEARS[0] else 1200000)))
        elif x <= 500000:
            tax = 0
    for cutoff, prior, rate in [
        (50000000, 125, 137),
        (20000000, 115, 125),
        (10000000, 110, 115),
        (5000000, 100, 110),
    ]:
        if x > cutoff and not (new and rate == 137):
            tax = min(tax * F(rate, 100), base(cutoff) * F(prior, 100) + x - cutoff)
            break
    return ten(tax * F(26, 25))


def cases():
    rows = []

    def add(tag, salary, age=34, resident=True, **extra):
        p = dict(salary=salary, age=age, resident=resident, **extra)
        rows.append(
            dict(
                id=f"T{len(rows)+1:04}",
                group=tag,
                profile=p,
                expected={
                    y: [reference(p, y, n) for n in (False, True)] for y in YEARS
                },
            )
        )

    for i in range(1, 31):
        add("calculator", i * 100000)
    for sd, thresholds in [
        (50000, [250000, 300000, 500000, 1000000]),
        (
            75000,
            [
                300000,
                400000,
                700000,
                800000,
                1000000,
                1200000,
                1500000,
                1600000,
                2000000,
                2400000,
                722220,
                1270588,
            ],
        ),
    ]:
        for threshold, d in product(
            [0, *thresholds, 5000000, 10000000, 20000000, 50000000],
            [-10, -1, 0, 1, 4, 5, 10, 10000, 500000],
        ):
            add("bands", sd + threshold + d)
    for age, resident, s in product(
        [59, 60, 79, 80],
        [True, False],
        [350000, 550000, 550010, 775000, 1275000, 5050010],
    ):
        add("age", s, age, resident)
    for k, cap, flags in [
        ("c", 150000, {}),
        ("nps", 50000, {}),
        ("interest", 200000, dict(limited=False)),
        ("interest", 30000, dict(limited=True)),
        ("health", 25000, dict(family_senior=False)),
        ("health", 50000, dict(family_senior=True)),
        ("parents", 25000, dict(parent_senior=False)),
        ("parents", 50000, dict(parent_senior=True)),
    ]:
        for d in (-100, -1, 0, 1, 100):
            add("cap", 1850000, **{k: cap + d}, **flags)
    for metro, rent, d in product(
        [True, False], [60000, 240000, 300000, 360000], [-100, 0, 100]
    ):
        add("hra", 1800000, basic=600000, hra=280000, rent=rent + d, metro=metro)
    add(
        "combined",
        1400000,
        basic=540000,
        hra=270000,
        rent=300000,
        metro=True,
        c=150000,
        nps=50000,
        parents=60000,
        parent_senior=True,
        health=22000,
        family_senior=False,
        interest=210000,
        limited=False,
    )
    # Marginal relief ends where normal tax with surcharge meets the cap.
    for year, sd in product(YEARS, [50000, 75000]):
        for boundary, prev, next_rate in [
            (5000000, 0, 10),
            (10000000, 10, 15),
            (20000000, 15, 25),
            (50000000, 25, 37),
        ]:
            if sd == 75000 and boundary == 50000000:
                continue
            # Base tax on the top 30% line at the boundary.
            offset = 187500 if sd == 50000 else (310000 if year == YEARS[0] else 420000)
            base = boundary * 3 // 10 - offset
            excess = F(base * (next_rate - prev) * 10, 1000 - 3 * (100 + next_rate))
            for d in (-10, 0, 10):
                add("relief exit", sd + boundary + ten(excess) + d)
    for d in (-10, 0, 10):
        add(
            "HRA actual cap",
            1600000,
            basic=600000,
            hra=240000 + d,
            rent=300000,
            metro=True,
        )
        add(
            "HRA metro cap",
            1600000,
            basic=600000,
            hra=320000,
            rent=360000 + d,
            metro=True,
        )
        add("salary floor", 50000 + d, c=150000)
    add("zero", 0)
    return rows


if __name__ == "__main__":
    (DATA / "cases.jsonl").write_text("".join(json.dumps(r) + "\n" for r in cases()))
