"""Unattended, offline Flash sweep. Run from the project root."""

import fcntl
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import psutil

from lab.run import guard

from .build import ROOT, load

LOG = Path("logs/v2-flash-full")
CHECKPOINT = ROOT / "flash-full.jsonl"


def note(message):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), message, flush=True)


def count():
    return len(CHECKPOINT.read_bytes().splitlines()) if CHECKPOINT.exists() else 0


def recovered():
    try:
        return guard() >= 55 and psutil.virtual_memory().available >= 13 * 2**30
    except MemoryError:
        return False


def attempt():
    with LOG.open("ab") as out:
        start = out.tell()
        proc = subprocess.Popen(
            [sys.executable, "-m", "eval_v2.run", "flash", "--full"],
            stdout=out,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            status = proc.wait()
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait()
    if status == 0:
        return True
    with LOG.open("rb") as log:
        log.seek(start)
        error = log.read().rstrip().splitlines()
    if not error or not error[-1].startswith(b"MemoryError: Stopped:"):
        raise SystemExit(f"Unexpected failure ({status}); see {LOG}")
    return False


def run():
    _, tasks, _ = load()
    stalled = 0
    while count() < len(tasks):
        if not recovered():
            note("Waiting for memory recovery (13 GiB available and 55% headroom)")
            while not recovered():
                time.sleep(30)
        before = count()
        note(f"Starting offline from {before}/{len(tasks)}")
        if attempt():
            break
        after = count()
        stalled = stalled + 1 if after == before else 0
        delay = min(900, 60 * 2 ** min(stalled, 4))
        note(f"Memory guard stopped at {after}; cooling down for {delay}s")
        time.sleep(delay)
    if count() != len(tasks):
        raise RuntimeError("Unexpected checkpoint size")
    report = ROOT / "flash-full-report.json"
    tmp = report.with_suffix(".json.tmp")
    with tmp.open("w") as out:
        subprocess.run(
            [sys.executable, "-m", "eval_v2.report", CHECKPOINT], stdout=out, check=True
        )
    tmp.replace(report)
    note(f"Completed: {report}")


def stop(signum, frame):
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1"
    )
    signal.signal(signal.SIGTERM, stop)
    with Path("logs/v2-supervisor.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        Path("logs/v2-flash-full.pid").write_text(f"{os.getpid()}\n")
        run()
