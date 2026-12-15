"""One row per structural template; mutations must execute, not just parse."""

from lab.fixtures import SCHEMA, SERVICES


def templates(service, g, minutes, percentile):
    sel = f'{{service="{service}"}}'
    w = f"[{minutes}m]"
    d = f"{minutes}m"
    cpu, limit, mem, http, buckets = (
        name + sel
        for name in (
            "cpu_cores",
            "cpu_limit",
            "memory_bytes",
            "http_total",
            "duration_seconds_bucket",
        )
    )
    failed = http.replace("{", '{code="500",')
    ok = http.replace("{", '{code="200",')

    def agg(op, x):
        return f"{op} by ({g}) ({x})"

    def total(x):
        return agg("sum", x)

    def rate(x):
        return f"rate({x}{w})"

    all_rate = total(rate(http))
    errors = total(rate(failed))
    fraction = f"{errors} / {all_rate}"
    statuses = "Include every HTTP status (200 and 500), including failures."

    def case(name, intent, query, before, after, **extra):
        if before not in query:
            raise ValueError(name)
        return (
            name,
            intent,
            query,
            {"contrast": query.replace(before, after, 1), **extra},
        )

    yield case(
        "traffic.rate",
        f"HTTP requests per second by {g} over {d}, accounting for resets. {statuses}",
        all_rate,
        http,
        ok,
        wrong_window=all_rate.replace(w, "[3m]"),
    )
    yield case(
        "traffic.increase",
        f"Estimated count of HTTP requests by {g} over {d}, correcting resets. {statuses}",
        total(f"increase({http}{w})"),
        "increase",
        "rate",
    )
    yield case(
        "traffic.instant",
        f"HTTP requests per second by {g} from the last two samples within {d}, correcting resets. {statuses}",
        total(f"irate({http}{w})"),
        "irate",
        "rate",
    )
    yield case(
        "traffic.peak",
        f"Highest individual pod HTTP 500 rate per second by {g} over {d}.",
        agg("max", rate(failed)),
        "max",
        "avg",
    )
    yield case(
        "traffic.mean",
        f"Mean across pods of HTTP 200 rate per second by {g} over {d}.",
        agg("avg", rate(ok)),
        "avg",
        "sum",
    )
    yield case(
        "traffic.resets",
        f"Total counter resets across HTTP series by {g} over {d}. {statuses}",
        total(f"resets({http}{w})"),
        "resets",
        "changes",
    )
    yield case(
        "traffic.spread",
        f"Population standard deviation across pods of HTTP 500 rates per second by {g} over {d}.",
        agg("stddev", rate(failed)),
        "stddev",
        "stdvar",
    )
    yield case(
        "traffic.balance",
        f"HTTP 200 rate minus HTTP 500 rate, both per second by {g} over {d}.",
        f"{total(rate(ok))} - {errors}",
        " - ",
        " + ",
    )
    yield case(
        "traffic.change",
        f"Absolute difference between current HTTP requests per second and the same rate {d} ago, by {g}. Use {d} windows. {statuses}",
        "abs(" + all_rate + " - " + all_rate.replace(w, w + " offset " + d) + ")",
        " - ",
        " + ",
    )
    yield case(
        "traffic.codes",
        f"Count how many HTTP status codes have positive total request rate over {d} in each {g}. {statuses}",
        agg("count", f"sum by ({g},code) ({rate(http)}) > 0"),
        http,
        ok,
    )

    other = 99 if percentile == 95 else 95
    dist = f"sum by (le,{g}) ({rate(buckets)})"
    q = f"histogram_quantile(0.{percentile},{dist})"
    yield case(
        "latency.quantile",
        f"Duration p{percentile} in seconds by {g} over {d}, accounting for resets.",
        q,
        f"0.{percentile}",
        f"0.{other}",
        no_rate=q.replace(rate(buckets), buckets),
        constant=f"0 * {q} + 1",
        wrong_window=q.replace(w, "[3m]"),
    )

    def bucket(le):
        return total(rate(buckets.replace("{", f'{{le="{le}",')))

    fast, count = bucket("0.5"), bucket("+Inf")
    yield case(
        "latency.slow",
        f"Fraction of durations strictly above 0.5 seconds by {g} over {d}, using bucket rates.",
        f"1 - {fast} / {count}",
        "0.5",
        "0.1",
    )
    yield case(
        "latency.band",
        f"Percentage of durations in (0.1,0.5] seconds by {g} over {d}, using bucket rates.",
        f"100 * ({fast} - {bucket('0.1')}) / {count}",
        "0.5",
        "1",
    )
    yield case(
        "latency.tail",
        f"Duration p99 minus p95 in seconds by {g} over {d}, using bucket rates.",
        f"histogram_quantile(0.99,{dist}) - histogram_quantile(0.95,{dist})",
        "0.95",
        "0.90",
    )
    yield case(
        "latency.worst",
        f"Largest individual pod p95 duration in seconds in each {g}, using {d} bucket rates.",
        agg("max", f"histogram_quantile(0.95,{rate(buckets)})"),
        "max",
        "avg",
    )
    yield case(
        "slo.percent",
        f"Percentage of all HTTP requests that returned 500 by {g} over {d}, using rates.",
        f"100 * ({fraction})",
        "100",
        "1",
    )
    yield case(
        "slo.burn",
        f"Burn rate by {g} over {d}: divide the HTTP 500 fraction of all requests by the error budget fraction for 99.9% availability. Use rates.",
        f"({fraction}) / 0.001",
        "0.001",
        "0.999",
        fraction_only=fraction,
    )
    yield case(
        "slo.excess",
        f"HTTP 500 requests per second minus allowed failures per second (0.1% of all traffic) by {g} over {d}.",
        f"{errors} - 0.001 * {all_rate}",
        "0.001",
        "0.01",
    )
    yield case(
        "slo.success",
        f"HTTP success percentage by {g} over {d}: 100 times one minus the fraction of all requests returning 500, using rates.",
        f"100 * (1 - {fraction})",
        "500",
        "200",
    )
    yield case(
        "slo.flag",
        f"For every {g}, return 1 if the HTTP 500 fraction of all requests exceeds 1% over {d}, else 0. Use rates.",
        f"{fraction} > bool 0.01",
        "0.01",
        "0.2",
    )

    util = f"avg_over_time({cpu}{w}) / {limit}"
    cpu_sum, capacity = total(cpu), total(limit)
    yield case(
        "cpu.worst",
        f"Highest per-pod CPU utilization fraction by {g}: divide each pod’s {d} mean cores by its current CPU limit before aggregating.",
        agg("max", util),
        "max",
        "avg",
        unaggregated=util,
    )
    share = f"sum by (pod,zone,cluster) ({rate(http)}) / on ({g}) group_left {all_rate}"
    yield case(
        "cpu.traffic_share",
        f"Each pod’s fraction of its {g} group’s HTTP request rate over {d}. Keep only pod, zone and cluster labels. {statuses}",
        share,
        http,
        ok,
        wrong_group=share.replace(
            g + ") group_left", ("cluster" if g == "zone" else "zone") + ") group_left"
        ).replace(
            "group_left " + all_rate,
            "group_left " + all_rate.replace(g, "cluster" if g == "zone" else "zone"),
        ),
    )
    yield case(
        "cpu.headroom",
        f"Total unused CPU cores by {g}: sum current pod limits minus current usage.",
        total(f"{limit} - {cpu}"),
        " - ",
        " + ",
    )
    yield case(
        "cpu.weighted",
        f"Current CPU utilization fraction by {g}: total cores divided by total limits.",
        f"{cpu_sum} / {capacity}",
        limit,
        cpu,
    )
    yield case(
        "cpu.unweighted",
        f"Unweighted mean of current per-pod CPU utilization fractions by {g}.",
        agg("avg", f"{cpu} / {limit}"),
        "avg",
        "max",
    )
    yield case(
        "cpu.range",
        f"Spread between highest and lowest current pod CPU cores by {g}.",
        f"{agg('max', cpu)} - {agg('min', cpu)}",
        "min",
        "avg",
    )
    yield case(
        "cpu.previous",
        f"Total CPU cores by {g} as of {d} ago.",
        total(f"{cpu} offset {d}"),
        f" offset {d}",
        "",
    )
    yield case(
        "cpu.growth",
        f"Current total CPU cores divided by total cores {d} ago, minus one, by {g}.",
        f"{cpu_sum} / {total(cpu + ' offset ' + d)} - 1",
        f" offset {d}",
        "",
    )
    yield case(
        "cpu.top",
        f"Select the two pods with highest current CPU cores per {g}. Keep the original series.",
        f"topk by ({g}) (2,{cpu})",
        "topk",
        "bottomk",
    )
    yield case(
        "cpu.bottom",
        f"Select the single pod with lowest current CPU utilization fraction (cores divided by limit) per {g}. Preserve pod labels.",
        f"bottomk by ({g}) (1,{cpu} / {limit})",
        "bottomk",
        "topk",
    )

    for key, op, wrong, description in [
        ("mean", "avg", "sum", "arithmetic mean"),
        ("max", "max", "min", "maximum"),
        ("min", "min", "max", "minimum"),
        ("stddev", "stddev", "stdvar", "population standard deviation"),
        ("variance", "stdvar", "stddev", "population variance"),
        ("pods", "count", "sum", "number of series"),
    ]:
        yield case(
            "memory." + key,
            f"Current memory_bytes by {g}: {description} across pods.",
            agg(op, mem),
            op,
            wrong,
        )
    yield case(
        "memory.median",
        f"Median current pod memory bytes by {g}.",
        f"quantile by ({g}) (0.5,{mem})",
        "0.5",
        "0.9",
    )
    yield case(
        "memory.mib",
        f"Total memory by {g} in MiB.",
        f"{total(mem)} / 1048576",
        "1048576",
        "1000000",
    )
    yield case(
        "memory.share",
        f"Fraction of service-wide memory bytes used by each {g}.",
        f"{total(mem)} / scalar(sum({mem}))",
        "scalar(sum",
        "scalar(avg",
    )
    yield case(
        "memory.density",
        f"Total memory bytes per current CPU core used by {g}, rounded to nearest integer.",
        f"round({total(mem)} / {cpu_sum})",
        cpu,
        limit,
    )

    for key, op, wrong, description in [
        ("mean", "avg", "max", "arithmetic mean"),
        ("peak", "max", "avg", "maximum"),
        ("low", "min", "max", "minimum"),
        ("spread", "stddev", "stdvar", "population standard deviation"),
        ("slope", "deriv", "delta", "linear regression slope in bytes per second"),
        ("delta", "delta", "deriv", "extrapolated gauge change in bytes"),
        ("samples", "count", "sum", "number of recorded samples"),
        ("changes", "changes", "count_over_time", "number of value changes"),
    ]:
        fn = op if op in ("deriv", "delta", "changes") else op + "_over_time"
        alt = (
            wrong
            if wrong in ("deriv", "delta", "count_over_time")
            else wrong + "_over_time"
        )
        yield case(
            "window." + key,
            f"For each pod compute the {description} of memory_bytes over {d}, then sum those results by {g}.",
            total(f"{fn}({mem}{w})"),
            fn,
            alt,
        )
    yield case(
        "window.forecast",
        f"Sum by {g} the linear regression forecasts of pod memory bytes 15 minutes ahead based on the last {d}.",
        total(f"predict_linear({mem}{w},900)"),
        "900",
        "15",
    )
    yield case(
        "window.quantile",
        f"Maximum by {g} of individual pods’ 90th percentiles of memory bytes over {d}.",
        agg("max", f"quantile_over_time(0.9,{mem}{w})"),
        "0.9",
        "0.5",
    )


def rows():
    for i, service in enumerate(SERVICES):
        for j, g in enumerate(("zone", "cluster")):
            for name, intent, query, mutants in templates(
                service, g, 5 if (i + j) % 2 else 10, 95 if (i // 2 + j) % 2 else 99
            ):
                yield (
                    name,
                    f"{SCHEMA}\nFor service {service}: {intent}\nReturn only one PromQL expression, no markdown or explanation.",
                    query,
                    mutants,
                )
