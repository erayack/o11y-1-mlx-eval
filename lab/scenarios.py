import base64
import io
import random

from PIL import Image, ImageDraw, ImageFont

from lab import SERVICES, Worker, write

# Each tuple separates trace localization, symptom, indirect signal and definitive evidence.
CAUSES = [
    (
        "memory limit",
        "kubelet",
        "container restarted",
        "RSS at 99% of cgroup limit",
        "lastState.terminated.reason=OOMKilled; cgroup oom_kill +1",
    ),
    (
        "CPU throttling",
        "scheduler",
        "response deadlines exceeded",
        "CPU usage approaching CPU quota",
        "CFS throttled time rose 55s/min; raising quota restored latency",
    ),
    (
        "connection leak",
        "postgres",
        "pool acquisition timeout",
        "checked-out connections never fall after requests finish",
        "pool audit found unreleased handles on completed requests; closing them cleared backlog",
    ),
    (
        "database lock",
        "postgres",
        "write latency increased",
        "blocked transactions rising",
        "pg_blocking_pids identifies an idle transaction; cancelling it drained blocked writes",
    ),
    (
        "redis eviction",
        "redis",
        "cache hit rate fell",
        "used memory near maxmemory",
        "evicted_keys rose with misses; increasing capacity stopped both",
    ),
    (
        "cache expiry",
        "redis",
        "cache hit rate fell",
        "misses repeat every 300s",
        "key expiry events aligned with every miss burst; jittered TTL removed spikes",
    ),
    (
        "consumer stopped",
        "queue",
        "message lag rising",
        "consumer heartbeat missing",
        "consumer group reports zero members; restarting consumers drained queue",
    ),
    (
        "producer burst",
        "queue",
        "message lag rising",
        "enqueue rate unusually high",
        "publish rate tripled above unchanged worker capacity; ending batch drained queue",
    ),
    (
        "DNS failure",
        "resolver",
        "upstream calls failed",
        "name resolution retries",
        "DNS replies SERVFAIL while direct-IP health checks pass; resolver recovery cleared errors",
    ),
    (
        "expired certificate",
        "gateway",
        "upstream calls failed",
        "TLS handshake retries",
        "x509 certificate expired at incident onset; renewal restored handshakes",
    ),
]


# Plausible, non-confirming replacements. Match the corresponding observation
# in character and word count, without padding or missing-data sentinel tokens.
ALTERNATIVES = [
    "lastState.terminated.exitCode=137; cgroup memory_peak +9%",
    "CPU usage rose during rollout; raising quota scheduled tomorrow",
    "pool audit found pending checkouts on inbound requests; halting retries reduced backlog",
    "pg_stat_activity lists twenty idle transactions; sampled writes show elevated latency",
    "used_memory grew with misses; increasing capacity being debated",
    "key expiry policy unchanged since last cache patch; shard CPU above baseline",
    "consumer group reports slow commits; restarting agents restored metrics",
    "publish rate climbed alongside worker CPU usage; evening batch scheduled tonight",
    "DNS queries spiked while direct-IP health checks passed; resolver traffic stayed elevated",
    "x509 certificate rotated before onset; services report handshake errors",
]


def incidents():
    cases = []
    for i, (details, alternate) in enumerate(zip(CAUSES, ALTERNATIVES, strict=True)):
        cause, component, symptom, signal, proof = details
        for j, svc in enumerate(SERVICES):
            n = 5 * i + j
            r = random.Random(n)
            options = [a[0] for a in CAUSES] + ["unknown"]
            r.shuffle(options)
            baseline = r.randint(50, 115)
            spike = r.randint(450, 1800)
            series = [baseline + r.randint(-12, 12) for _ in range(5)] + [
                spike + r.randint(-45, 45) for _ in range(5)
            ]
            # Two matched pairs per story. A distraction changes the context,
            # never the answerability. Only one observation differs within a pair.
            for distractor in (False, True):
                context = [
                    f"12:00 UTC | {svc} p95 latency (ms), 1m intervals: {series}"
                ]
                if distractor:
                    other = SERVICES[(j + 1) % len(SERVICES)]
                    context.append(f"12:04 | {other} deployed revision {n + 20}")
                context.append(f"12:05 | {svc}: {symptom}")
                extras = [
                    f"trace {n + 100}: {svc} > {component} stalled {spike - 55}ms",
                    signal,
                    f"{svc}: p95 exceeded the alert threshold on two samples",
                ]
                count = r.randint(0, 2) if distractor else r.randint(1, 3)
                observations = r.sample(extras, count)
                slot = r.randrange(count + 1)
                times = sorted(r.sample(range(6, 10), count + 1))
                modes = (
                    ("misleading", "insufficient")
                    if distractor
                    else ("complete", "partial")
                )
                for mode, observation in zip(modes, (proof, alternate), strict=True):
                    lines = observations.copy()
                    lines.insert(slot, observation)
                    evidence = context + [
                        f"12:{minute:02} | {line}"
                        for minute, line in zip(times, lines, strict=True)
                    ]
                    proven = observation == proof
                    cases.append(
                        {
                            "kind": "incident",
                            "category": mode,
                            "service": svc,
                            "story": n,
                            "options": options,
                            "evidence": evidence,
                            "reference": cause if proven else "unknown",
                            "cause": cause,
                            "decisive": proof,
                            "latency": series,
                            "grading": "exact option; unknown unless direct confirmation is visible",
                        }
                    )
    random.Random(117).shuffle(cases)
    for index, case in enumerate(cases):
        yield dict(id=f"i2-{index:03}", **case)


def render(panel, values):
    image = Image.new("RGB", (760, 300), "#14293a")
    d = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=18)
    small = ImageFont.load_default(size=14)
    d.text((18, 14), panel["title"] + "   /   " + panel["unit"], font=font)
    d.text((18, 48), panel["expr"], font=small, fill="#9ac6dc")
    if values:
        lo, hi = panel["min"], panel["max"]
        points = []
        for j in range(5):
            y = 85 + j * 42
            d.line((98, y, 720, y), fill="#375064")
            d.text((10, y - 8), f"{hi - (hi - lo) * j / 4:.2f}", font=small)
        for j, v in enumerate(values):
            x = 98 + j * 124
            points.append((x, 253 - (v - lo) * 168 / (hi - lo)))
            d.text((x - 15, 264), f"01:{25 + j}", font=small)
        d.line(points, width=3, fill="#64ddc8")
    else:
        d.text((325, 150), "Query error", font=font)
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def dashboards(e):
    for n in range(50):
        svc = SERVICES[n % 5]
        zone = "east" if n % 10 < 5 else "west"
        k = n // 10
        selector = f'{{service="{svc}",zone="{zone}"}}'
        expr = f"sum(cpu_cores{selector})"
        title = f"{svc} / {zone} total CPU"
        unit = "cores"
        if k == 1:
            unit = "bytes"
        if k == 2:
            expr = f'sum(cpu_cores{{service="{svc}"}})'
        if k == 3:
            expr = expr.replace("sum", "avg")
        if k == 4:
            expr = expr[:-1]
        result = e.run(expr)
        assert ("syntax" in result) == (k == 4)
        vals = [] if k == 4 else [float(v) for _, v in result["worlds"][0][0]["values"]]
        panel = {
            "title": title,
            "unit": unit,
            "expr": expr,
            "values": vals,
            "min": 0,
            "max": round(max(vals or [1]) * 1.05, 4),
        }
        opts = [
            "correct",
            "wrong unit",
            "missing zone",
            "wrong aggregation",
            "syntax error",
        ]
        ref = opts[k]
        random.Random(n).shuffle(opts)
        yield {
            "kind": "dashboard",
            "id": f"d-{n:02}",
            "category": "panel audit",
            "intent": "Does the expression and unit match the title? Pick the primary defect.",
            "dashboard": panel,
            "options": opts,
            "reference": ref,
            "png": render(panel, vals),
            "grading": "exact option",
        }


if __name__ == "__main__":
    write("incidents", incidents())
    e = Worker()
    write("dashboards", dashboards(e))
    e.close()
