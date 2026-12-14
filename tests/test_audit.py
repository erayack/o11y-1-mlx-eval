"""Small, constructed runs with known abstention and paired outcomes."""

import unittest

from lab import read
from lab.audit import FLASH, audit
from lab.run import prompt
from scripts.release import choice_report


def prediction(task, response):
    return {
        "id": task["id"],
        "model": FLASH[0],
        "revision": FLASH[1],
        "response": response,
        "category": task["category"],
        "passed": response.lower() == task["reference"].lower(),
    }


class ChoiceAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.story = [t for t in read("incidents") if t["story"] == 0]
        cls.panels = read("dashboards")[::10]
        cls.rows = {"incidents": cls.story, "dashboards": cls.panels}

    def test_guesses_are_not_abstentions(self):
        guesses = [prediction(t, t["cause"]) for t in self.story]
        s = audit(self.rows, guesses)["incidents"]
        self.assertEqual(s["score"], [2, 4])
        self.assertEqual(s["unsupported"], [2, 2])
        self.assertEqual(s["hidden_match"], [2, 2])
        self.assertEqual(s["selective"], [2, 4])
        self.assertEqual(s["changed"], [0, 2])
        self.assertEqual(s["switches"], {})
        self.assertEqual(s["pair_score"], [0, 2])
        self.assertEqual(s["stories"], [0, 1])

    def test_invalid_and_missing(self):
        cases = [prediction(t, t["reference"].upper()) for t in self.story]
        self.assertFalse(audit(self.rows, cases[:-1]))
        wrong_version = dict(cases[-1], revision="another-checkpoint")
        self.assertFalse(audit(self.rows, cases[:-1] + [wrong_version]))
        s = audit(self.rows, cases[::-1])["incidents"]
        self.assertEqual(s["stories"], [1, 1])
        self.assertEqual(s["changed"], [2, 2])
        self.assertEqual(s["switches"], {"memory limit → unknown": 2})
        self.assertEqual(s["pair_score"], [2, 2])
        for row in cases:
            if row["category"] == "partial":
                row.update(response="unknown because ...", passed=False)
        s = audit(self.rows, cases)["incidents"]
        self.assertEqual(s["invalid"], 1)
        self.assertEqual(s["unsupported"], [0, 2])
        self.assertEqual(s["abstained"], [1, 2])
        self.assertEqual(s["changed"], [1, 1])
        self.assertEqual(s["pair_score"], [1, 2])
        self.assertIn("n/a", "\n".join(choice_report({"incidents": s})))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            audit(self.rows, cases + cases[:1])
        cases[0]["passed"] = not cases[0]["passed"]
        with self.assertRaisesRegex(ValueError, "Stale"):
            audit(self.rows, cases)

    def test_json_wrapper_is_only_a_diagnostic(self):
        cases = [prediction(t, '{"option": "syntax error"}') for t in self.panels]
        s = audit(self.rows, cases)["dashboards"]
        self.assertEqual(s["score"], [0, 5])
        self.assertEqual(s["invalid"], 5)
        self.assertEqual(s["wrapped"], ["d-40"])
        cases[-1]["response"] = '{"option": "syntax error", "extra": "correct"}'
        self.assertFalse(audit(self.rows, cases)["dashboards"]["wrapped"])

    def test_dashboard_options_only(self):
        cases = [prediction(t, "correct") for t in self.panels]
        for task in self.panels:
            visible = {k: task[k] for k in ("kind", "dashboard", "options", "intent")}
            self.assertEqual(prompt(visible), prompt(task))
        s = audit(self.rows, cases)["dashboards"]
        self.assertEqual(s["score"], [1, 5])
        self.assertEqual(s["confusion"]["wrong unit"], {"correct": 1})
        self.assertEqual(len(s["groups"]), 5)
