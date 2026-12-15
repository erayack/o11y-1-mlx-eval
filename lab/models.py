"""Model downloads and capability checks. No model code or tool calls are executed by probes."""

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

from lab import read
from lab.run import MODELS, guard

EXTRA = {
    "mtp": (
        "manojm321/o11y-1-flash-4bit-mlx-mtp",
        "fb87c48ad27a9ba5c5c1a8db54e05ee3b15177e4",
    ),
    "promql": (
        "AsyncBuilds/qwen3-1.7b-promql",
        "bdcba0284b8fc5506f993adfb67a6d3c75186311",
    ),
}


def fetch(name):
    from huggingface_hub import snapshot_download

    repo, rev = (MODELS | EXTRA)[name]
    patterns = ["*.gguf"] if name == "promql" else None
    if name == "flash" and shutil.disk_usage(Path.home()).free < 21 * 2**30:
        raise RuntimeError("Need at least 21 GiB free to start Flash download")
    print(snapshot_download(repo, revision=rev, allow_patterns=patterns))


def doctor():
    from huggingface_hub import snapshot_download

    print(platform.platform(), platform.machine(), "pressure headroom", guard(), "%")
    for name, (repo, rev) in (MODELS | EXTRA).items():
        try:
            path = Path(snapshot_download(repo, revision=rev, local_files_only=True))
            weights = list(path.glob("*.safetensors" if name != "promql" else "*.gguf"))
            print(
                name,
                rev,
                len(weights),
                "weight files",
                round(sum(x.stat().st_size for x in weights) / 2**30, 3),
                "GiB",
            )
        except FileNotFoundError:
            print(name, "not cached")
    print("llama-server", shutil.which("llama-server"))
    print(
        "Flash MLX-LM path: text only; use server probes for multimodal or tool support. Official Q8 not selected: exceeds 24 GiB budget."
    )


def probe(port, name):
    import httpx

    panel = read("dashboards")[10]
    calls = {
        "vision": dict(
            messages=[
                dict(
                    role="user",
                    content=[
                        dict(
                            type="text",
                            text="Read the unit in the title. Return only bytes or cores.",
                        ),
                        dict(
                            type="image_url",
                            image_url={"url": "data:image/png;base64," + panel["png"]},
                        ),
                    ],
                )
            ]
        ),
        "tools": dict(
            messages=[
                dict(role="user", content="Call list_metrics now with no arguments.")
            ],
            tools=[
                dict(
                    type="function",
                    function=dict(
                        name="list_metrics",
                        description="List synthetic metrics",
                        parameters={"type": "object", "properties": {}},
                    ),
                )
            ],
        ),
    }
    for key, payload in calls.items():
        result = dict(probe=key, model=name, revision=os.environ["MODEL_REVISION"])
        try:
            with httpx.Client(trust_env=False, timeout=90) as c:
                r = c.post(
                    f"http://127.0.0.1:{port}/v1/chat/completions",
                    json=dict(model=name, temperature=0, max_tokens=96, **payload),
                )
                r.raise_for_status()
                msg = r.json()["choices"][0]["message"]
            result["passed"] = (
                msg.get("content", "").strip().lower() == "bytes"
                if key == "vision"
                else any(
                    x["function"]["name"] == "list_metrics"
                    for x in msg.get("tool_calls", [])
                )
            )
        except Exception as e:
            result["error"] = str(e)
        print(result)
        with open("logs/probes.jsonl", "a") as file:
            file.write(json.dumps(result) + "\n")


def monitored(args, module="lab.run"):
    guard()
    child = subprocess.Popen([sys.executable, "-m", module, *args])
    try:
        while child.poll() is None:
            time.sleep(1)
            guard()
        if child.returncode:
            raise SystemExit(child.returncode)
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    Path("logs").mkdir(exist_ok=True)
    if sys.argv[1:2] == ["run"]:
        monitored(sys.argv[2:])
        sys.exit()
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["fetch", "doctor", "probe"])
    parser.add_argument("name", nargs="?", default="flash")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    if args.action == "fetch":
        fetch(args.name)
    elif args.action == "doctor":
        doctor()
    else:
        probe(args.port, args.name)
