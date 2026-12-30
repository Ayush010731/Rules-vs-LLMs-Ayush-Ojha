import unittest, json
from unittest.mock import patch
from urllib.error import HTTPError
from io import BytesIO
from .batches import clean, stream, LABELS, inject, load
from .detectors import fit, scan, POLICIES
from .review import prompt, request, vocabulary, decode


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train = clean([1])
        cls.base = clean([12])[:40]
        cls.m = fit(cls.train)

    def test_source(self):
        for i in range(1, 13):
            records = load(i)
            self.assertEqual(len(records), 1500)
            self.assertTrue(
                all(r["created_date"].startswith(f"2023-{i:02}-15") for r in records)
            )
        self.assertGreater(int(load(0)[0]["total"]), 18000)
        self.assertTrue(all(r["closed_date"] < r["created_date"] for r in load(14)))

    def test_mutations(self):
        before = json.dumps(self.base)
        for c in LABELS:
            for seed in (123, 124):
                rows, indices = inject(self.base, c, 0.1, seed)
                self.assertEqual(
                    indices, {i for i, r in enumerate(rows) if r != self.base[i]}
                )
                self.assertEqual(len(indices), 40 if c == "a" else 4)
                self.assertEqual((rows, indices), inject(self.base, c, 0.1, seed))
                for policy in POLICIES.values():
                    hits = scan(rows, self.m, policy)
                    self.assertTrue(set(hits) <= LABELS.keys())
        self.assertEqual(before, json.dumps(self.base))
        with self.assertRaises(ValueError):
            inject(self.base, "g", 0, 12)

    def test_referral(self):
        r = self.base[0]
        row = r | {
            "resolution_description": "Duplicate. The original complaint is still open."
        }
        self.assertNotIn("k", scan([row], self.m, POLICIES["rule"]))
        row["resolution_description"] = "The current case is still open."
        self.assertIn("k", scan([row], self.m, POLICIES["rule"]))

    def test_labels(self):
        for _, code, rows, indices in stream(self.base, 1, 40, 0.10, 8):
            if code in ("a", "b", "c", "d", "e", "h"):
                self.assertTrue(
                    indices <= set(scan(rows, self.m, POLICIES["rule"])[code])
                )

    def test_privacy(self):
        records = [
            r | dict(descriptor="private-person@hidden.invalid") for r in self.base
        ]
        message, idx = prompt(records, 3, vocabulary(self.train))
        self.assertEqual(len(idx), 12)
        self.assertNotIn("private-person", message)
        for row in records:
            self.assertNotIn(row["unique_key"], message)

    def test_retry(self):
        body = {"candidates": [{"content": {"parts": [{"text": '{"alerts":[]}'}]}}]}
        with patch("builtins.print"), patch(
            "project_b.review.urlopen",
            side_effect=[
                HTTPError("mock", 503, "busy", {}, None),
                BytesIO(json.dumps(body).encode()),
            ],
        ), patch("project_b.review.time.sleep") as sleep:
            result = request("test", [0], "dummy")
            self.assertEqual(result["retries"], 1)
            sleep.assert_called_once_with(15)
        body["candidates"][0]["content"]["parts"][0][
            "text"
        ] = '{"alerts":[{"code":"a","reason":"missing","rows":[19]}]}'
        with self.assertRaises(ValueError):
            decode(body, [1])
