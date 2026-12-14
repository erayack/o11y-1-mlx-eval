import base64
import hashlib
import io
import json
import unittest
from collections import Counter

from fastapi.testclient import TestClient
from PIL import Image

from lab import CATS, Worker, api, match, queries, read, repairs
from lab.scenarios import dashboards, incidents


class Lab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = Worker()

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def test_results(self):
        r = self.w.run("sum(cpu_cores)")["worlds"]
        self.assertEqual(len(r), 5)
        self.assertEqual(len(r[0][0]["values"]), 6)
        self.assertFalse(match(r, self.w.run("avg(cpu_cores)")["worlds"]))
        self.assertFalse(match(r, self.w.run("sum by(zone) (cpu_cores)")["worlds"]))
        self.assertEqual(self.w.run("absent_metric")["worlds"], [[]] * 5)
        self.assertIn("syntax", self.w.run("up{"))
        self.assertIn("error", self.w.run("max_over_time((sum(cpu_cores))[20m:1s])"))

    def test_api(self):
        c = TestClient(api.app)
        self.assertEqual(c.get("/").status_code, 200)
        for name in api.rows:
            self.assertEqual(c.get("/api/case/" + name + "/0").status_code, 200)
        self.assertEqual(c.get("/api/case/queries/-1").status_code, 404)
        path = "/api/run/queries/0"
        self.assertEqual(c.get(path, params={"q": "x" * 769}).status_code, 422)
        self.assertFalse(c.get(path, params={"q": "sum("}).json()["passed"])
        self.assertTrue(
            c.get(path, params={"q": api.rows["queries"][0]["reference"]}).json()[
                "passed"
            ]
        )

    def test_data(self):
        rows = api.rows
        self.assertEqual(
            {k: len(v) for k, v in rows.items()},
            {"queries": 300, "incidents": 200, "dashboards": 50, "repairs": 10000},
        )
        self.assertEqual(
            len({r["id"] for group in rows.values() for r in group}), 10550
        )
        self.assertEqual(
            Counter(r["family"] for r in rows["repairs"]), {x: 1000 for x in CATS}
        )
        self.assertEqual(len({r["correct_query"] for r in rows["repairs"]}), 10000)
        self.assertFalse(
            {r["correct_query"] for r in rows["repairs"]}
            & {r["reference"] for r in rows["queries"]}
        )
        for r in rows["incidents"]:
            self.assertEqual(
                r["reference"] == "unknown",
                r["decisive"] not in " ".join(r["evidence"]),
            )
        for r in rows["dashboards"]:
            Image.open(io.BytesIO(base64.b64decode(r["png"]))).verify()

    def test_artifacts(self):
        from lab.run import MODELS, score

        tasks = {r["id"]: r for group in api.rows.values() for r in group}
        seen = set()
        for r in api.artifacts("predictions"):
            identity = (r["model"], r["revision"], r["id"])
            self.assertNotIn(identity, seen)
            seen.add(identity)
            task = tasks[r["id"]]
            self.assertEqual(task["category"], r["category"])
            if (r["model"], r["revision"]) == MODELS["flash"] and r[
                "runtime"
            ].startswith("mlx-lm "):
                fields = (
                    "model",
                    "revision",
                    "hardware",
                    "runtime",
                    "cache_mib",
                    "prefill_step",
                )
                # Bind the response to the exact dataset row, not just the ID and grade.
                payload = [{key: r[key] for key in fields}, task, 1]
                fingerprint = hashlib.sha256(
                    json.dumps(payload, sort_keys=True).encode()
                )
                self.assertEqual(r["key"], fingerprint.hexdigest(), r["id"])
            grade = score(task, r["response"], self.w)
            self.assertEqual(r["passed"], grade["passed"])
            self.assertEqual(r.get("valid"), grade.get("valid"))
        for r in api.artifacts("hardware"):
            self.assertEqual(r["prompt_tokens"], r["context"])
            self.assertGreater(r["ttft"], 0)


def replay():
    w = Worker()
    try:
        for name, items in [
            ("queries", queries(w)),
            ("incidents", incidents()),
            ("dashboards", dashboards(w)),
            ("repairs", repairs(w)),
        ]:
            for a, b in zip(read(name), items, strict=True):
                if a != b:
                    raise ValueError("replay mismatch: " + a["id"])
            print(name, "replayed")
    finally:
        w.close()


if __name__ == "__main__":
    replay()
