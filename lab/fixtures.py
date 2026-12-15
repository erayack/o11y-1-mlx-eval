import itertools
import json
import math
import subprocess
from pathlib import Path

DATA = Path("datasets")
DATA.mkdir(exist_ok=True)
SERVICES = ["cart", "pay", "search", "auth", "orders"]
SCHEMA = "cpu_cores, cpu_limit, memory_bytes: gauges; http_total: counter with code=200|500; duration_seconds_bucket: classic counter histogram with le=0.1|0.5|1|+Inf. Common labels service=cart|pay|search|auth|orders, zone=east|west, cluster=blue|green, pod. Scrape interval 60s."


class Worker:
    def __init__(self, *, histogram_probe=False, v2=False, visible=False):
        if (visible and not v2) or (histogram_probe and v2):
            raise ValueError("incompatible fixture modes")
        args = ["./worker"] + (["--histogram-probe"] if histogram_probe else [])
        if v2:
            args = ["work/v2/worker", "--v2-visible" if visible else "--v2"]
        self.p = subprocess.Popen(
            args,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

    def run(self, q):
        self.p.stdin.write(json.dumps(q) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def close(self):
        self.p.stdin.close()
        self.p.wait()
        self.p.stdout.close()


def match(a, b):
    def index(world):
        return {
            (tuple(sorted(s["metric"].items())), t): float(v)
            for s in (world or [])
            for t, v in s["values"]
        }

    if not a or not b or len(a) != len(b):
        return False
    for x, y in zip(a, b):
        l, r = index(x), index(y)
        if l.keys() != r.keys() or any(
            not math.isclose(v, r[k], rel_tol=1e-6, abs_tol=1e-9)
            and not (math.isnan(v) and math.isnan(r[k]))
            for k, v in l.items()
        ):
            return False
    return True


def write(name, rows):
    path = DATA / (name + ".jsonl")
    tmp = path.with_suffix(".tmp")
    n = 0
    with tmp.open("w") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
            n += 1
    tmp.replace(path)
    print(name, n, flush=True)


def read(name):
    with (DATA / (name + ".jsonl")).open() as f:
        return [json.loads(line) for line in f]


def queries(engine):
    for i, (svc, g, w) in enumerate(
        itertools.product(SERVICES, ["zone", "cluster", "pod"], [5, 10])
    ):
        sel = "{" + f'service="{svc}"' + "}"
        http = "http_total" + sel
        win = f"[{w}m]"
        total = f"sum by ({g}) (rate({http}{win}))"
        bad = total.replace("http_total{", 'http_total{code="500",')
        ratio = f"{bad} / {total}"
        cpu = "cpu_cores" + sel
        mem = "memory_bytes" + sel
        quant = 0.95 if w == 5 else 0.99
        selector = {"zone": "east", "cluster": "blue", "pod": svc + "-0"}[g]
        missing = {"zone": "west", "cluster": "green", "pod": svc + "-3"}[g]
        for j, (cat, intent, q) in enumerate(
            [
                (
                    "selectors",
                    f'List {"CPU cores" if w == 5 else "memory bytes"} per pod for {g}="{selector}".',
                    (cpu if w == 5 else mem)[:-1] + "," + g + '="' + selector + '"}',
                ),
                (
                    "aggregation",
                    f"{'Sum' if w == 5 else 'Average'} memory in bytes by {g}.",
                    f"{'sum' if w == 5 else 'avg'} by ({g}) ({mem})",
                ),
                (
                    "rates",
                    f"HTTP requests per second by {g}, over {w}m, accounting for resets.",
                    total,
                ),
                (
                    "ratios",
                    f"HTTP 500 percentage by {g}, {w}m window.",
                    f"100 * {ratio}",
                ),
                (
                    "histograms",
                    f"Duration p{int(quant * 100)} in seconds by {g} over {w}m.",
                    f"histogram_quantile({quant},sum by (le,{g}) (rate(duration_seconds_bucket{sel}{win})))",
                ),
                (
                    "kubernetes",
                    f"Highest per-pod CPU limit utilization fraction by {g} using {w}m average usage and current limit.",
                    f"max by ({g}) (avg_over_time({cpu}{win}) / cpu_limit{sel})",
                ),
                (
                    "matching",
                    f"Each pod’s share of its {g} group’s {w}m request rate. Keep pod, zone and cluster labels.",
                    "sum by (pod,zone,cluster) (rate("
                    + http
                    + win
                    + f")) / on ({g}) group_left {total}",
                ),
                (
                    "offset",
                    f"Total CPU by {g} as of {w}m ago.",
                    f"sum by ({g}) ({cpu} offset {w}m)",
                ),
                (
                    "missing",
                    f'Return absent_over_time for pod {svc}-3 with {g}="{missing}" on {"cpu_cores" if w == 5 else "memory_bytes"} over {w}m.',
                    f'absent_over_time({"cpu_cores" if w == 5 else "memory_bytes"}{{service="{svc}",pod="{svc}-3"'
                    + (
                        {
                            "pod": "",
                            "zone": ',zone="west"',
                            "cluster": ',cluster="green"',
                        }[g]
                    )
                    + "}"
                    + win
                    + ")",
                ),
                (
                    "slo",
                    f"Burn rate for 99.9% availability (HTTP 500 failures) by {g} over {w}m.",
                    ratio + " / 0.001",
                ),
            ]
        ):
            result = engine.run(q)
            assert any(result.get("worlds", [])), (q, result)
            yield {
                "id": f"q-{10 * i + j:03}",
                "kind": "query",
                "category": cat,
                "difficulty": [
                    "easy",
                    "easy",
                    "medium",
                    "medium",
                    "hard",
                    "hard",
                    "hard",
                    "medium",
                    "medium",
                    "hard",
                ][j],
                "intent": f"For service {svc}: {intent}",
                "schema": SCHEMA,
                "reference": q,
                "worlds": result["worlds"],
                "grading": "series labels + timestamps + values; rtol 1e-6, atol 1e-9",
            }


CATS = [
    "syntax",
    "aggregation",
    "grouping",
    "rate",
    "denominator",
    "matcher",
    "vector",
    "histogram",
    "window",
    "unchanged",
]


def repairs(engine):
    seen = set()
    for k, cat in enumerate(CATS):
        for i, (svc, g, w) in enumerate(
            itertools.product(
                SERVICES,
                ["zone", "cluster", "zone,cluster", "service,zone", "service,cluster"],
                range(4, 44),
            )
        ):
            sel = '{service="' + svc + '"}'
            win = f"[{w}m]"
            rate = f"rate(http_total{sel}{win})"
            sumby = f"sum by ({g})"
            total = f"{sumby} ({rate})"
            err = total.replace("http_total{", 'http_total{code="500",')
            hist = f"max by ({g}) (histogram_quantile(0.9,sum by (le,pod,{g}) (rate(duration_seconds_bucket{sel}{win}))))"
            ratio = f"100 * {err} / {total}"
            usage = f"avg_over_time(cpu_cores{sel}{win})"
            limit = f"sum by ({g}) (cpu_limit{sel})"
            share = f"{usage} / on ({g}) group_left {limit}"
            peak = f"max by ({g}) (max_over_time(memory_bytes{sel}{win}))"
            low = f"min by ({g}) (min_over_time(cpu_cores{sel}{win}))"
            success = err.replace("500", "200")
            avg = f"avg by ({g}) ({usage})"
            volume = total.replace("rate(", "increase(")
            good, bad, task = [
                (peak, peak[:-1], "peak memory in bytes"),
                (avg, usage, "mean of per-pod average CPU cores"),
                (low, low.replace(f"min by ({g})", "min"), "minimum CPU cores"),
                (
                    success,
                    success.replace("rate(", "increase("),
                    "HTTP 200 rate per second",
                ),
                (
                    ratio.replace("500", "200"),
                    "100 * " + success,
                    "HTTP 200 percentage",
                ),
                (err, err.replace("500", "200"), "HTTP 500 rate"),
                (
                    share,
                    share.replace(f"on ({g})", "on (service)"),
                    "each pod’s average CPU cores divided by the current sum of CPU limits in its group; retain pod labels",
                ),
                (
                    hist,
                    hist.replace("le,", "", 1),
                    "maximum per-pod p90 duration in seconds",
                ),
                (
                    volume,
                    volume.replace(win, "[3m]"),
                    "total HTTP request count increase",
                ),
                (
                    f"max by ({g}) ({usage})",
                    f"max by ({g}) ({usage})",
                    "maximum of per-pod mean CPU cores",
                ),
            ][k]
            ref = engine.run(good)
            alt = engine.run(bad)
            assert any(ref.get("worlds", [])), (good, ref)
            if k == 0:
                assert "syntax" in alt
            elif k == 6:
                assert "many-to-many" in alt.get("error", ""), alt
            else:
                assert "worlds" in alt and match(ref["worlds"], alt["worlds"]) == (
                    k == 9
                ), (good, bad, alt)
            key = ref["canonical"]
            assert key not in seen, key
            seen.add(key)
            yield {
                "id": f"r-{k * 1000 + i:04}",
                "family": cat,
                "split": "test" if k == 7 else "validation" if k == 6 else "train",
                "intent": f"For {svc}, compute {task} grouped by {g} over {w}m.",
                "broken_query": bad,
                "correct_query": good,
                "error_types": [] if k == 9 else [cat],
                "fixture_count": 5,
                "validation": "parse_error"
                if k == 0
                else "execution_error"
                if k == 6
                else "identical"
                if k == 9
                else "divergent",
            }
