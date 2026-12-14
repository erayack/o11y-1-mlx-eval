"""Independent fixture challenges. Never included in the 300 scored prompts."""

import unittest

from lab import Worker, match, read

# Intent, reference, plausible executable mistake. Different operations, not
# service/window substitutions in the original generation templates.
CONTRASTS = [
    (
        "CPU headroom in cores, not utilization",
        "cpu_limit - cpu_cores",
        "cpu_cores / cpu_limit",
    ),
    (
        "Count CPU series at or above 0.5 cores per service, including zeros",
        "sum by(service) (cpu_cores >= bool 0.5)",
        "count by(service) (cpu_cores >= bool 0.5)",
    ),
    (
        "Largest per-pod memory footprint in MiB per cluster, retain pod identity",
        "topk by(cluster) (1, memory_bytes) / 1024^2",
        "max by(cluster) (memory_bytes) / 1024^2",
    ),
    (
        "Change in memory since ten minutes ago, not the range of values",
        "memory_bytes - memory_bytes offset 10m",
        "max_over_time(memory_bytes[10m]) - min_over_time(memory_bytes[10m])",
    ),
    (
        "Count series per service with at least one counter reset in the last 15 minutes",
        "sum by(service) (resets(http_total[15m]) > bool 0)",
        "sum by(service) (changes(http_total[15m]) > bool 0)",
    ),
]


class FixtureContrasts(unittest.TestCase):
    def test_percentile_probe(self):
        worker = Worker(histogram_probe=True)
        self.addCleanup(worker.close)
        cases = [r for r in read("queries") if r["category"] == "histograms"]
        self.assertEqual(len(cases), 30)
        for row in cases:
            query = row["reference"]
            other = (
                query.replace("0.95", "0.99", 1)
                if "0.95" in query
                else query.replace("0.99", "0.95", 1)
            )
            a = worker.run(query)["worlds"]
            b = worker.run(other)["worlds"]
            self.assertEqual(len(a), 1)
            self.assertTrue(a[0] and b[0])
            self.assertFalse(match(a, b), row["id"])

    def test_discrimination(self):
        worker = Worker()
        self.addCleanup(worker.close)
        for intent, reference, mutation in CONTRASTS:
            with self.subTest(intent=intent):
                a = worker.run(reference)["worlds"]
                b = worker.run(mutation)["worlds"]
                self.assertEqual(len(a), 5)
                self.assertEqual(len(b), 5)
                self.assertTrue(all(a) and all(b))
                for x, y in zip(a, b, strict=True):
                    self.assertFalse(match([x], [y]))
