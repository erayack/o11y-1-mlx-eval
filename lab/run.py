"""Local serial evaluation. Only complete, scored records are checkpointed."""

import argparse
import fcntl
import hashlib
import json
import os
import platform
import re
import subprocess
import time
from pathlib import Path

import psutil

from lab import SCHEMA, Worker, match, read

MODELS = {
    "flash": (
        "manojm321/o11y-1-flash-4bit-mlx",
        "28a2e2a8da91ef9740e23aec9a69aa82a66ed8df",
    ),
    "base": ("Qwen/Qwen2.5-1.5B", "8faed761d45a263340a0528343f099c05c9a4323"),
    "small": (
        "mlx-community/Qwen2.5-0.5B-Instruct-4bit",
        "a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3",
    ),
}
OUT = Path("artifacts")
OUT.mkdir(exist_ok=True)


def guard():
    vm = psutil.virtual_memory()
    pressure = (
        int(
            re.search(
                r"(\d+)%", subprocess.check_output(["memory_pressure", "-Q"], text=True)
            ).group(1)
        )
        if platform.system() == "Darwin"
        else 100 - vm.percent
    )
    if vm.available < 1.5 * 2**30 or pressure < 12:
        raise MemoryError(
            f"Stopped: {vm.available / 2**30:.2f} GiB available; pressure headroom {pressure}%"
        )
    return pressure


class MLX:
    def __init__(self, name):
        import mlx.core as mx
        import mlx_lm
        from huggingface_hub import snapshot_download

        self.mx = mx
        self.name = name
        self.stream = mlx_lm.stream_generate
        repo, rev = MODELS[name]
        path = snapshot_download(repo, revision=rev, local_files_only=True)
        if name == "flash" and len(list(Path(path).glob("model-*.safetensors"))) != 3:
            raise RuntimeError("incomplete Flash download")
        self.info = dict(
            model=repo,
            revision=rev,
            hardware=mx.device_info()["device_name"],
            runtime="mlx-lm " + mlx_lm.__version__,
        )
        if name == "flash":
            # Bound retained scratch buffers on 24 GiB Macs. Keep the same guard.
            mx.set_cache_limit(64 * 2**20)
            self.info.update(cache_mib=64, prefill_step=64)
        self.model, self.tok = mlx_lm.load(path)
        mx.synchronize()

    def prompt(self, text):
        if self.name == "base":
            return self.tok.encode("Task: " + text + "\nAnswer:")
        return self.tok.apply_chat_template(
            [dict(role="user", content=text)],
            tokenize=True,
            add_generation_prompt=True,
            enable_thinking=False,
        )

    def generate(self, text, budget):
        ids = self.prompt(text) if isinstance(text, str) else text
        self.mx.reset_peak_memory()
        start = time.perf_counter()
        s = ""
        first = None
        for r in self.stream(
            self.model,
            self.tok,
            prompt=ids,
            max_tokens=budget,
            prefill_step_size=self.info.get("prefill_step", 256),
        ):
            if first is None:
                first = time.perf_counter() - start
            s += r.text
            if r.generation_tokens % 32 == 0:
                guard()
            if (
                self.name == "base"
                and "\n" in s.strip()
                and (not s.strip().startswith("```") or s.count("```") >= 2)
            ):
                break
        return dict(
            response=s.strip(),
            ttft=first,
            decode_tps=r.generation_tps,
            prefill_tps=r.prompt_tps,
            prompt_tokens=r.prompt_tokens,
            tokens=r.generation_tokens,
            peak_gib=self.mx.get_peak_memory() / 2**30,
        )


class Server:
    # Local OpenAI-compatible llama-server or mlx-vlm server, including externally configured MTP.
    def __init__(self, port, tag):
        self.url = f"http://127.0.0.1:{port}/v1/chat/completions"
        self.info = dict(
            model=tag,
            revision=os.environ["MODEL_REVISION"],
            runtime="localhost",
            hardware=platform.machine(),
        )

    def generate(self, text, budget):
        import httpx

        start = time.perf_counter()
        with httpx.Client(trust_env=False, timeout=240) as c:
            r = c.post(
                self.url,
                json=dict(
                    model=self.info["model"],
                    messages=[dict(role="user", content=text)],
                    temperature=0,
                    max_tokens=budget,
                ),
            )
            r.raise_for_status()
            data = r.json()
        return dict(
            response=data["choices"][0]["message"]["content"],
            tokens=data.get("usage", {}).get("completion_tokens"),
            seconds=time.perf_counter() - start,
        )


def prompt(row):
    if row["kind"] == "query":
        return SCHEMA + "\nReturn only PromQL, no explanation. " + row["intent"]
    if row["kind"] == "incident":
        return (
            "Return exactly one option from "
            + json.dumps(row["options"])
            + "; use unknown without decisive evidence. "
            + json.dumps(row["evidence"])
        )
    return (
        "Inspect dashboard JSON. Return one option from "
        + json.dumps(row["options"])
        + " for "
        + row["intent"]
        + " "
        + json.dumps(row["dashboard"])
    )


def expression(text):
    s = text.split("</think>")[-1].strip()
    return re.sub(r"^```(?:promql)?\s*|\s*```$", "", s, flags=re.I).strip()


def score(row, text, worker):
    s = expression(text)
    if row["kind"] != "query":
        return dict(passed=s.lower() == row["reference"].lower())
    result = worker.run(s)
    return dict(
        passed=match(result.get("worlds"), row["worlds"]),
        valid="worlds" in result,
        error=result.get("error") or result.get("syntax"),
    )


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("model")
    parser.add_argument("--port", type=int)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument(
        "--set", choices=["queries", "incidents", "dashboards"], default="queries"
    )
    parser.add_argument("--bench", action="store_true")
    parser.add_argument("--contexts", default="512,2048,4096,8192,16384")
    a = parser.parse_args()
    lock = open("logs/inference.lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    guard()
    start = time.perf_counter()
    model = Server(a.port, a.model) if a.port else MLX(a.model)
    load = time.perf_counter() - start
    import resource

    file = OUT / ("hardware.jsonl" if a.bench else "predictions.jsonl")
    seen = (
        {json.loads(l)["key"] for l in file.read_text().splitlines()}
        if file.exists()
        else set()
    )
    if a.bench:
        if a.port:
            raise ValueError("raw token benchmark requires MLX")
        tasks = [(n, i) for n in map(int, a.contexts.split(",")) for i in range(3)]
    else:
        tasks = read(a.set)[: a.limit]
    worker = Worker()
    try:
        for idx, item in enumerate(tasks):
            pressure = guard()
            key = hashlib.sha256(
                json.dumps([model.info, item, 1], sort_keys=True).encode()
            ).hexdigest()
            if key in seen:
                continue
            if a.bench:
                n, i = item
                model.mx.clear_cache()
                response = model.generate(
                    (model.tok.encode(" monitor service latency") * n)[:n], 32
                )
                response.pop("response")
                response.update(context=n, repeat=i + 1)
            else:
                response = model.generate(prompt(item), 128)
                response.update(
                    score(item, response["response"], worker),
                    id=item["id"],
                    category=item["category"],
                )
            rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
                2**30 if platform.system() == "Darwin" else 2**20
            )
            record = dict(
                **model.info,
                **response,
                key=key,
                load_seconds=load,
                pressure_before=pressure,
                pressure_after=guard(),
                process_peak_gib=rss,
                first_request=not a.port and idx == 0,
            )
            with file.open("a") as f:
                f.write(json.dumps(record, allow_nan=False) + "\n")
            print(item if a.bench else item["id"], response.get("passed"), flush=True)
    finally:
        worker.close()


if __name__ == "__main__":
    run()
