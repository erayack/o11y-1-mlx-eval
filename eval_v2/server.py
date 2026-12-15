"""Local stdio only. The worker constructs just the normal world."""

import json
from contextlib import closing

from mcp.server.fastmcp import FastMCP

from lab.fixtures import Worker

server = FastMCP("o11y-eval", log_level="WARNING")


@server.tool()
def query_range(query: str) -> str:
    """Execute one PromQL expression. Show up to eight series, six one-minute steps, oldest first."""
    if len(query.encode()) > 768:
        return json.dumps({"error": "query too long"})
    with closing(Worker(v2=True, visible=True)) as worker:
        result = worker.run(query)
    if "worlds" not in result:
        return json.dumps(result)
    (series,) = result["worlds"]
    samples = []
    for s in series[:8]:
        values = [[t, format(float(v), ".6g")] for t, v in s["values"]]
        sample = {"labels": s["metric"], "values": values}
        if len(json.dumps(samples + [sample])) > 4000:
            break
        samples.append(sample)
    return json.dumps(
        {"series_count": len(series), "samples": samples}, separators=(",", ":")
    )


if __name__ == "__main__":
    server.run(transport="stdio")
