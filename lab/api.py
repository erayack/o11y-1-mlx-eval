import json
import subprocess
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles

from lab import match, read
from lab.audit import audit

app = FastAPI(docs_url=None, redoc_url=None)
rows = {name: read(name) for name in ["queries", "repairs", "incidents", "dashboards"]}
slots = threading.BoundedSemaphore(2)


def artifacts(name):
    p = Path("artifacts") / (name + ".jsonl")
    return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []


@app.get("/api/catalog")
def catalog():
    predictions = artifacts("predictions")
    return dict(
        sizes={k: len(v) for k, v in rows.items()},
        predictions=predictions,
        audit=audit(rows, predictions),
        hardware=artifacts("hardware"),
    )


@app.get("/api/case/{name}/{index}")
def case(name: str, index: int):
    if name not in rows or not 0 <= index < len(rows[name]):
        raise HTTPException(404)
    return rows[name][index]


@app.get("/api/run/{name}/{index}")
def execute(name: str, index: int, q: str = Query(max_length=768)):
    if name not in ["queries", "repairs"]:
        raise HTTPException(404)
    row = case(name, index)
    if not slots.acquire(False):
        raise HTTPException(429, "Busy. Retry shortly.")
    try:
        queries = [q] if name == "queries" else [q, row["correct_query"]]
        p = subprocess.run(
            ["./worker"],
            input="".join(json.dumps(s) + "\n" for s in queries),
            capture_output=True,
            text=True,
            timeout=3,
            env={"GOMEMLIMIT": "96MiB", "GOMAXPROCS": "1"},
        )
        if p.returncode:
            raise HTTPException(422, "Worker rejected this query")
        result, *other = map(json.loads, p.stdout.splitlines())
        reference = other[0]["worlds"] if other else row["worlds"]
        return dict(
            result=result,
            expected=reference,
            passed=match(result.get("worlds"), reference),
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(408, "Execution budget exhausted")
    finally:
        slots.release()


app.mount("/", StaticFiles(directory="apps/web/dist", html=True))
