"""Matched first draft, unassisted review and fixed MCP feedback review."""

import argparse
import asyncio
import fcntl
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from lab.audit import expression
from lab.models import monitored
from lab.run import MLX, MODELS, guard

from .build import ROOT, encode, load

PILOT = (
    "latency.quantile",
    "cpu.traffic_share",
    "cpu.worst",
    "traffic.rate",
    "slo.burn",
    "latency.tail",
    "traffic.change",
    "memory.share",
    "window.forecast",
    "slo.flag",
)


@asynccontextmanager
async def session():
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "eval_v2.server"]
    )
    async with (
        stdio_client(params) as (reader, writer),
        ClientSession(reader, writer) as client,
    ):
        await client.initialize()
        yield client


async def investigate(model, client, task):
    prompt = task["prompt"]
    draft = model.generate(prompt, 128)
    query = expression(draft["response"])

    def revise(observation):
        text = (
            prompt
            + "\nYour first draft: "
            + query
            + "\nExecution result: "
            + observation
            + "\nReview the draft against the original request. Keep it if correct, otherwise fix it. Return only the final PromQL expression."
        )
        return dict(prompt=text, **model.generate(text, 128))

    blind = revise("not available")
    args = {"query": query}
    result = await asyncio.wait_for(client.call_tool("query_range", args), timeout=15)
    if result.isError:
        raise RuntimeError(result.content)
    observation = result.content[0].text
    return {
        "draft": dict(prompt=prompt, **draft),
        "blind": blind,
        "tool": {"name": "query_range", "arguments": args, "result": observation},
        "mcp": revise(observation),
    }


def select(tasks, keys, pilot):
    if not pilot:
        return list(tasks)
    return [
        [id for id, k in keys.items() if k["template"] == name][i]
        for i, name in enumerate(PILOT)
    ]


async def run(args):
    fingerprint, tasks, keys = load()
    ids = select(tasks, keys, not args.full)
    output = ROOT / (args.model + ("-full" if args.full else "-pilot") + ".jsonl")
    repo, rev = MODELS[args.model]
    done = set()
    if output.exists():
        for r in map(json.loads, output.read_text().splitlines()):
            if (
                (r["dataset"], r["model"], r["revision"]) != (fingerprint, repo, rev)
                or r["id"] not in ids
                or r["id"] in done
            ):
                raise ValueError("incompatible checkpoint")
            done.add(r["id"])
    if len(done) == len(ids):
        return
    model = MLX(args.model)
    async with session() as client:
        with output.open("a") as out:
            for id in ids:
                if id in done:
                    continue
                guard()
                trace = await investigate(model, client, tasks[id])
                out.write(
                    encode(dict(id=id, dataset=fingerprint, **model.info, **trace))
                )
                out.flush()
                done.add(id)
                print(len(done), len(ids), id, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.child:
        monitored([*sys.argv[1:], "--child"], module="eval_v2.run")
    else:
        Path("logs").mkdir(exist_ok=True)
        with open("logs/inference.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            asyncio.run(run(args))
