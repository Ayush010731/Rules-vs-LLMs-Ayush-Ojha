import json, unittest
from unittest.mock import patch
from .engine import DATA, YEARS, BOOL, calculate, hand, COMPILED
from .fixtures import cases
from .parser import parse


def corpus():
    for line in (DATA / "descriptions.txt").read_text(encoding="utf8").splitlines():
        label, text = line.split("|")
        if label == "?":
            yield text, None
            continue
        age, status, salary, *extra = label.split()
        p = dict(age=int(age), resident=status == "R", salary=int(salary))
        for pair in extra:
            key, value = pair.split("=")
            p[key] = bool(int(value)) if key in BOOL else int(value)
        yield text, p


class Tests(unittest.TestCase):
    def test_frozen(self):
        rows = [
            json.loads(line) for line in (DATA / "cases.jsonl").read_text().splitlines()
        ]
        self.assertEqual(rows, cases())
        self.assertGreaterEqual(len(rows), 200)
        for y in YEARS:
            self.assertEqual(hand(y), COMPILED[y])
            for row in rows:
                for mode in ("hand", "compiled"):
                    with self.subTest(year=y, case=row["id"], mode=mode):
                        out = calculate(row["profile"], y, mode)
                        self.assertEqual(
                            [out[k]["payable"] for k in ("old", "new")],
                            row["expected"][y],
                        )
                        for k in ("old", "new"):
                            t = out[k]["trace"]
                            self.assertEqual(
                                t["slab tax"]
                                - t["s87A"]
                                + t["FA s2 surcharge %, amount"][1]
                                - t["FA s2 marginal relief"]
                                + t["FA s2 HEC"],
                                t["s288B before"],
                            )

    def test_language(self):
        self.assertGreaterEqual(len(list(corpus())), 50)
        for t, expected in corpus():
            with self.subTest(text=t):
                if expected is None:
                    with self.assertRaises(ValueError):
                        parse(t)
                else:
                    self.assertEqual(parse(t), expected)

    def test_known(self):
        for salary, y, regime, n in [
            (1275000, 1, "new", 0),
            (1275010, 1, "new", 10),
            (775010, 0, "new", 10),
            (550010, 0, "old", 13000),
            (1575000, 0, "new", 145600),
            (2475000, 1, "new", 312000),
            (5050010, 0, "old", 1365010),
        ]:
            self.assertEqual(
                calculate(dict(salary=salary, age=25, resident=True), YEARS[y])[regime][
                    "payable"
                ],
                n,
            )

    def test_invalid(self):
        for bad in [
            dict(salary=-1),
            dict(age=True),
            dict(parents=100),
            dict(interest=1),
            dict(rent=20),
            dict(business=1),
            dict(resident="yes"),
        ]:
            with self.assertRaises(ValueError):
                calculate(dict(salary=100, age=25, resident=True) | bad, YEARS[0])

    @patch("project_a.gemini.generate")
    def test_query_contract(self, call):
        p = dict(age=30, salary=1000000, resident=True)
        call.return_value = ({}, {})
        self.assertIn("error", calculate(p, YEARS[0], "query"))
        call.return_value = (
            {
                "old": dict(payable=80, taxable=100, trace={}),
                "new": dict(payable=30, taxable=50, trace={}),
            },
            {},
        )
        self.assertEqual(calculate(p, YEARS[1], "query")["savings"], 50)
        self.assertIn("1200000", call.call_args.args[0])
        self.assertNotIn("expected", call.call_args.args[0])

    def test_year_and_grouping(self):
        with self.assertRaises(ValueError):
            parse("30, resident, salary 1,2 LPA, no claims")
        with self.assertRaises(ValueError):
            calculate(dict(age=28, resident=True, salary=2000000), "2026-27")

    def test_cross_year_choice(self):
        sample = dict(
            salary=1300000,
            age=32,
            resident=True,
            c=150000,
            interest=200000,
            limited=False,
            nps=50000,
        )
        before, after = [calculate(sample, y) for y in YEARS]
        self.assertEqual(before["choice"], "old")
        self.assertEqual(after["choice"], "new")
        self.assertEqual(before["old"], after["old"])
        self.assertEqual(after["savings"], after["old"]["payable"] - 26000)
