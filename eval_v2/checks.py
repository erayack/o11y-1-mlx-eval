import json
import tempfile
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path

from lab.fixtures import Worker

from .build import ROOT, digest, encode, load
from .report import report
from .run import investigate, session


class Checks(unittest.TestCase):
    def setUp(self):
        self.dataset, self.tasks, self.keys = load()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "external.jsonl"

    def prediction(self, id, answer):
        return {
            "id": id,
            "dataset": self.dataset,
            "model": "test",
            "revision": "1",
            "condition": "import",
            "response": answer,
            "correct": True,
        }

    def test_import(self):
        self.path.write_text(
            "".join(
                encode(self.prediction(id, key["reference"]))
                for id, key in self.keys.items()
            )
        )
        r = report([self.path])
        self.assertTrue(r["complete"])
        self.assertEqual(r["runs"][0]["macro"], 1)
        self.assertEqual(
            Counter(k["shape"] for k in self.keys.values()).most_common()[-1][1], 10
        )
        self.assertEqual(len(r["runs"][0]["templates"]), 50)

    def test_invalid_import(self):
        id = next(iter(self.keys))
        r = self.prediction(id, "vector(0)")
        self.path.write_text(encode(r))
        with self.assertRaises(ValueError):
            report([self.path])
        self.assertEqual(report([self.path], True)["runs"][0]["accuracy"], 0)
        for rows in (
            [r, r],
            [dict(r, dataset="v1")],
            [dict(r, id="q-001")],
            [r, dict(r, condition="second", id=list(self.keys)[1])],
        ):
            self.path.write_text("".join(map(encode, rows)))
            with self.assertRaises(ValueError):
                report([self.path], True)

    def test_feedback_controls(self):
        a, b = list(self.keys)[:2]
        gold = self.keys[a]["reference"]
        second = self.keys[b]["reference"]

        def trace(id, first, last):
            return {
                "id": id,
                "dataset": self.dataset,
                "model": "scripted",
                "revision": "1",
                "draft": {"response": first},
                "blind": {"response": first},
                "mcp": {"response": last},
            }

        self.path.write_text(
            encode(trace(a, "bad(", gold)) + encode(trace(b, second, "vector(0)"))
        )
        pair = report([self.path], True)["comparisons"][-1]
        self.assertEqual(
            (pair["fixed"], pair["regressed"], pair["macro_delta"]), (1, 1, 0)
        )

    def test_histogram_and_groups(self):
        data = (ROOT / "mutants.jsonl").read_bytes()
        self.assertEqual(
            digest(data),
            json.loads((ROOT / "manifest.json").read_text())["sha256"]["mutants"],
        )
        mutants = list(map(json.loads, data.splitlines()))
        self.assertEqual(len(mutants), 570)
        self.assertTrue(all(m["rejected_in"] for m in mutants))
        with closing(Worker(v2=True)) as worker:
            for id, key in self.keys.items():
                if key["template"] == "latency.quantile":
                    checks = {
                        m["fault"]: m["rejected_in"] for m in mutants if m["id"] == id
                    }
                    for fault in ("contrast", "constant", "no_rate"):
                        self.assertEqual(checks[fault], list(range(5)))
                if key["template"] == "cpu.traffic_share":
                    for world in worker.run(key["reference"])["worlds"]:
                        self.assertIn(len(world), (7, 8))
                        self.assertTrue(
                            all(0 < float(v) < 1 for s in world for _, v in s["values"])
                        )


class MCP(unittest.IsolatedAsyncioTestCase):
    async def test_isolation(self):
        _, tasks, keys = load()
        id = next(iter(tasks))
        q = keys[id]["reference"]

        class Scripted:
            def generate(self, prompt, budget):
                return {"response": q}

        async with session() as client:
            self.assertEqual(
                [t.name for t in (await client.list_tools()).tools], ["query_range"]
            )
            result = await investigate(Scripted(), client, tasks[id])
            obs = json.loads(result["tool"]["result"])
            self.assertEqual(set(obs), {"series_count", "samples"})
            self.assertEqual(obs["series_count"], 2)
            self.assertNotIn("series_count", result["blind"]["prompt"])
            self.assertIn("series_count", result["mcp"]["prompt"])
            r = await client.call_tool(
                "query_range", {"query": "sum(resets(http_total[10m]))"}
            )
            self.assertTrue(
                all(
                    float(v) == 0
                    for _, v in json.loads(r.content[0].text)["samples"][0]["values"]
                )
            )
            r = await client.call_tool("query_range", {"query": "bad("})
            self.assertIn("syntax", json.loads(r.content[0].text))


if __name__ == "__main__":
    unittest.main()
