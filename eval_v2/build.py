import hashlib
import json
import math
import subprocess
from contextlib import closing
from pathlib import Path

from lab.fixtures import Worker, match

from .tasks import rows

ROOT = Path("work/v2")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(row):
    return json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n"


def build():
    tasks = list(rows())
    shapes = subprocess.run(
        [ROOT / "shape"],
        input="".join(q + "\n" for _, _, q, _ in tasks),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    seen = {}
    prompts = []
    keys = []
    contrasts = []
    with closing(Worker(v2=True)) as worker:
        for (name, prompt, q, mutants), shape in zip(tasks, shapes, strict=True):
            if seen.setdefault(shape, name) != name:
                raise ValueError((shape, name, seen[shape]))
            id = "v2-" + digest(prompt.encode())[:16]
            worlds = worker.run(q)["worlds"]
            if (
                len(worlds) != 5
                or not all(worlds)
                or not all(
                    (name in ("cpu.top", "cpu.bottom") or len(s["values"]) == 6)
                    and all(math.isfinite(float(v)) for _, v in s["values"])
                    for world in worlds
                    for s in world
                )
            ):
                raise ValueError(q)
            if name.startswith("latency.") and name in (
                "latency.worst",
                "latency.quantile",
            ):
                for world in worlds:
                    vals = [float(v) for s in world for _, v in s["values"]]
                    if not (0.5 < min(vals) < max(vals) < 1):
                        raise ValueError(q)
            for fault, mutation in mutants.items():
                wrong = worker.run(mutation)["worlds"]
                rejected = [
                    i
                    for i, (x, y) in enumerate(zip(worlds, wrong, strict=True))
                    if not match([x], [y])
                ]
                if not rejected:
                    raise ValueError((name, q, mutation))
                contrasts.append(
                    {
                        "id": id,
                        "fault": fault,
                        "query": mutation,
                        "rejected_in": rejected,
                    }
                )
            prompts.append({"id": id, "prompt": prompt})
            keys.append(
                {
                    "id": id,
                    "template": name,
                    "shape": shape,
                    "reference": q,
                    "worlds_sha256": digest(encode(worlds).encode()),
                }
            )
    if (
        len(seen) < 50
        or len(set(seen.values())) != len(seen)
        or len({r["id"] for r in keys}) != len(tasks)
    ):
        raise ValueError("template or id collision")
    hashes = {}
    for file, items in [("tasks", prompts), ("keys", keys), ("mutants", contrasts)]:
        payload = "".join(map(encode, items)).encode()
        hashes[file] = digest(payload)
        (ROOT / (file + ".jsonl")).write_bytes(payload)
    manifest = {
        "version": 2,
        "templates": len(seen),
        "tasks": len(tasks),
        "mutations": len(contrasts),
        "sha256": hashes,
    }
    (ROOT / "manifest.json").write_text(encode(manifest))
    print(manifest)


def load():
    manifest = json.loads((ROOT / "manifest.json").read_text())
    data = []
    for name in ("tasks", "keys"):
        payload = (ROOT / (name + ".jsonl")).read_bytes()
        if digest(payload) != manifest["sha256"][name]:
            raise ValueError("artifact drift: " + name)
        data.append({r["id"]: r for r in map(json.loads, payload.splitlines())})
    return digest(encode(manifest).encode()), *data


if __name__ == "__main__":
    build()
