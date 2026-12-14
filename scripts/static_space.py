"""Build a free HF Static Space from the checked Docker bundle. No uploads."""

import gzip, json, os, shutil, subprocess, tempfile
from pathlib import Path
from scripts.release import ROOT, SPACE, manifest, records
from lab import read
from lab.audit import audit

src = ROOT / SPACE
assert manifest(src) == (src / "SHA256SUMS").read_text()
out = Path("static-space")
if out.exists():
    assert (out / "SHA256SUMS").read_text() == manifest(out)
    shutil.rmtree(out)
shutil.copytree("apps/web/dist", out)
index = out / "index.html"
index.write_text(
    index.read_text().replace("<head>", '<head><script src="./local.js"></script>')
)
for file in ["local.js", "prom-worker.js"]:
    shutil.copyfile("apps/web/" + file, out / file)
go = Path(subprocess.check_output(["go", "env", "GOROOT"], text=True).strip())
runtime = next(go.glob("*/wasm/wasm_exec.js"))
shutil.copyfile(runtime, out / "wasm_exec.js")
shutil.copyfile(go / "LICENSE", out / "GO-LICENSE.txt")
with tempfile.TemporaryDirectory() as temp:
    wasm = Path(temp) / "worker.wasm"
    subprocess.run(
        ["go", "build", "-trimpath", "-ldflags=-s -w", "-o", str(wasm), "."],
        env=dict(os.environ, GOOS="js", GOARCH="wasm", CGO_ENABLED="0"),
        check=True,
    )
    (out / "engine.bin").write_bytes(gzip.compress(wasm.read_bytes(), mtime=0))
shutil.copyfile("datasets/LICENSE", out / "DATA-LICENSE.txt")
for f in ["LICENSE", "THIRD_PARTY_NOTICES.txt", "main.go", "browser_js.go", "go.mod", "go.sum", "REPORT.md"]:
    shutil.copyfile(f, out / f)
card = (
    (src / "README.md")
    .read_text()
    .replace("sdk: docker\napp_port: 7860", "sdk: static\napp_file: index.html")
    .replace(
        "Queries are submitted to the Space server. Do not enter secrets or production data. Uses a local Prometheus Go engine with no remote data sources, six time steps, five worlds, bounded samples and a three-second process deadline.",
        "Queries run in your browser using the Prometheus Go engine compiled to WebAssembly. No query text is sent to the Space server. Requires a modern browser with WebAssembly and DecompressionStream. Each execution gets a new Web Worker and a three-second query budget after startup.",
    )
)
(out / "README.md").write_text(card)
folder = out / "data"
folder.mkdir()
sizes = {}
choice_rows = {}
for name in ["queries", "repairs", "incidents", "dashboards"]:
    rows = read(name)
    sizes[name] = len(rows)
    if name in ("incidents", "dashboards"):
        choice_rows[name] = rows
    for i in range(0, len(rows), 100):
        (folder / f"{name}-{i // 100}.json").write_text(
            json.dumps(rows[i : i + 100], separators=(",", ":"))
        )
predictions = records("predictions")
(folder / "catalog.json").write_text(
    json.dumps(
        dict(
            sizes=sizes,
            hardware=records("hardware"),
            predictions=predictions,
            audit=audit(choice_rows, predictions),
        )
    )
)
(out / "SHA256SUMS").write_text(manifest(out))
