"""Verify saved feedback and make a compact, read-only view for Model Arena."""

import json
from pathlib import Path

from lab.audit import expression

from .build import load
from .report import report
from .server import query_range


def export():
    fingerprint, tasks, keys = load()
    source = Path("artifacts/v2/flash-full.jsonl")
    scores = report([source])
    assert scores == json.loads(source.with_name("flash-full-report.json").read_text())
    rows = []
    for trace in map(json.loads, source.read_text().splitlines()):
        id = trace["id"]
        tool = trace["tool"]
        draft = trace["draft"]
        prompt = tasks[id]["prompt"]
        assert trace["dataset"] == fingerprint and draft["prompt"] == prompt
        query = expression(draft["response"])
        assert tool["name"] == "query_range" and tool["arguments"] == {"query": query}
        assert query_range(query) == tool["result"], id
        assert (
            trace["blind"]["prompt"].replace(
                "Execution result: not available", "Execution result: " + tool["result"]
            )
            == trace["mcp"]["prompt"]
        )
        rows.append(
            {
                "id": id,
                "template": keys[id]["template"],
                "intent": prompt.splitlines()[1],
                "reference": keys[id]["reference"],
                "observation": json.loads(tool["result"]),
                "answers": [
                    {
                        "text": trace[run["condition"]]["response"],
                        "status": run["scores"][id],
                    }
                    for run in scores["runs"]
                ],
            }
        )
    out = Path("apps/web/public/feedback.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rows, separators=(",", ":")) + "\n")
    print("Verified", len(rows), "traces")


if __name__ == "__main__":
    export()
