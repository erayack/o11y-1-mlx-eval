"""Regression tests for the incident v1 answerability leaks."""

import unittest
from collections import Counter, defaultdict

from lab import read
from lab.run import prompt
from lab.scenarios import incidents


class IncidentPairs(unittest.TestCase):
    def test_pairs(self):
        rows = read("incidents")
        self.assertEqual(rows, list(incidents()))
        stories = defaultdict(dict)
        for index, row in enumerate(rows):
            self.assertEqual(row["id"], f"i2-{index:03}")
            stories[row["story"]][row["category"]] = row
            visible = {k: row[k] for k in ("kind", "options", "evidence")}
            self.assertEqual(prompt(row), prompt(visible))
            self.assertIn(row["reference"], row["options"])
        self.assertEqual(len(stories), 50)
        for cases in stories.values():
            for yes, no in [("complete", "partial"), ("misleading", "insufficient")]:
                a, b = cases[yes], cases[no]
                self.assertEqual(a["reference"], a["cause"])
                self.assertEqual(b["reference"], "unknown")
                self.assertEqual(a["cause"], b["cause"])
                self.assertEqual(a["options"], b["options"])
                self.assertEqual(a["latency"], b["latency"])
                changes = [
                    (x, y)
                    for x, y in zip(a["evidence"], b["evidence"], strict=True)
                    if x != y
                ]
                self.assertEqual(len(changes), 1)
                self.assertIn(a["decisive"], changes[0][0])
                self.assertNotIn(a["decisive"], prompt(b))

    def test_shortcuts(self):
        rows = read("incidents")

        # Even a lookup table that memorizes these joint features cannot win.
        def features(row):
            return (
                tuple(row["options"]),
                tuple(row["latency"]),
                tuple(
                    (s.split(" | ")[0], len(s), len(s.split())) for s in row["evidence"]
                ),
            )

        self.assertEqual(
            *(
                Counter(
                    features(r) for r in rows if (r["reference"] == "unknown") == answer
                )
                for answer in (True, False)
            )
        )
        for rule in [lambda e: len(e) < 5, lambda e: not e[-1].startswith("12:09")]:
            hits = sum(
                rule(r["evidence"]) == (r["reference"] == "unknown") for r in rows
            )
            self.assertEqual(hits, 100)
