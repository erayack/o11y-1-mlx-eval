# O11y-1 Lab / O11y-1 Mac

Independent evaluation tools for [Grafana O11y-1 Flash](https://huggingface.co/grafanalabs/o11y-1-flash) and local baselines. Not affiliated with Grafana. No training, paid APIs or production access. See [REPORT.md](REPORT.md) for actual coverage. A download, adapter or working baseline is not evidence that Flash inference works.

[Live browser lab](https://huggingface.co/spaces/erayack/O11y-1-Lab) · [Evaluation dataset](https://huggingface.co/datasets/erayack/O11y-1-Eval) · [Repair examples](https://huggingface.co/datasets/erayack/PromQL-Repair-10K)

**174/300 PromQL tasks passed all five fixtures.** 292 expressions executed, including 118 that gave incorrect results. Only 30 tasks have both Qwen baselines. These synthetic prompts reuse ten task templates and do not measure end-to-end Grafana performance.

We evaluated the [community 4-bit MLX conversion](https://huggingface.co/manojm321/o11y-1-flash-4bit-mlx), not the original BF16 checkpoint. On an M4 Pro with 24 GiB, three runs completed at each of 512, 2,048, 4,096 and 8,192 tokens. The 16,384-token attempt stopped at the memory guard; this is not a model context limit. The Flash runner uses a 64 MiB MLX allocation cache and 64-token prefill chunks. See the [failure analysis](artifacts/flash-notes.md).

## Try the lab

Apple Silicon: Go 1.23.6+, Node 24, uv, Python 3.13, npm. Run from the repository root. Checked-in fixtures and measured JSONL let you explore without loading an LLM.

```sh
make setup && make doctor
make serve  # http://127.0.0.1:18762
```

Alternatively `make docker && docker run --rm --memory=1g --cpus=2 -p 127.0.0.1:18762:7860 o11y-lab:local`. The public HF Static Space uses the same engine compiled to WebAssembly. `make static-space` stages the public version in `static-space/` after the Docker dry run. Queries in that version stay in a browser Web Worker; the optional Docker version serves FastAPI on port 7860. The bundled CPU app executes user queries locally on synthetic series and displays recorded answers. It never runs a submitted query against a real Prometheus server. Don't put secrets in a URL. Apply ingress request limits when operating publicly.

The overview opens a runnable HTTP error percentage task. Playground grades edits across all fixtures. Doctor includes correct no-op controls. Incident Room also contains the panel audits. Arena and Hardware Explorer show only completed runs; reload after adding results. The API is read-only and does not provide arbitrary model endpoints.

## Reproduce

```sh
make generate      # replace synthetic JSONL from deterministic generators
make validate      # typecheck, build, API/unit tests, replay all generated records
# With make serve running in another terminal:
(cd apps/web && npx playwright install chromium)
make browser       # or set CHROME=/absolute/path/to/chrome
make release-dry-run
```

Generation uses fixed enumeration and per-story random seeds. `main.go` supplies 90 minutes of minute samples, 5 services × 4 pods, using Prometheus Go v0.302.1. Worlds: normal, one pod index resetting per service, periodic lost scrapes, burst, absent pod index 3. Evaluate 01:25–01:30 UTC on 1970-01-01. No subqueries. Each API request gets a fresh worker; two workers maximum, 768-byte expression limit, 100k samples per evaluation, one-second evaluation timeout and three-second parent deadline. `GOMEMLIMIT` is a soft bound, not an OS sandbox.

See [evaluation](cards/eval.md) and [repair](cards/repair.md) for prompts, splits and limitations. Repairs use template edits, then parser canonicalization and executable rejection tests, not general AST rewriting. 50 incident stories reuse ten causal mechanisms; partial evidence may strongly suggest a cause without satisfying the direct-confirmation rubric. Panel JSON is a simplified specification. Neither the data nor the scores demonstrate production reliability.

## Local models

```sh
make download MODEL=small  # pinned MLX 0.5B Instruct
make evaluate MODEL=small N=30
make benchmark MODEL=small
make download MODEL=flash  # ~15 GiB community 4-bit checkpoint
make evaluate MODEL=flash N=300  # skips already recorded rows
make evaluate MODEL=flash SET=incidents N=200
make evaluate MODEL=flash SET=dashboards N=50  # JSON, not image
# On 24 GiB start with the contexts that completed on our machine:
.venv/bin/python models.py run flash --bench --contexts 512,2048,4096,8192
make report
```

`base` is the unadapted Qwen2.5-1.5B completion model, not Grafana's Qwen3.8-27B parent. Base uses a completion prefix and stops after a line or fenced block; chat models use their template with thinking disabled where supported. Greedy decoding, 128-token ceiling. We strip surrounding code fences and a completed thinking prefix, not explanatory prose. Each request is independent. Results are keyed by revision, task, runtime and protocol version; repeat commands resume. Re-run with a fresh artifacts directory for a fresh replicate. The first 30 PromQL tasks cover one service only. Do not extrapolate this sample.

MLX benchmarks use 32 generated tokens maximum and repeated synthetic input at 512/2048/4096/8192/16384 tokens, three runs each. One model load per invocation; first request after load and subsequent warm requests are distinguished, not OS cold-cache measurements. Raw JSONL includes load seconds, TTFT, MLX throughput, MLX peak allocation, process high-water RSS, and macOS memory-pressure headroom before/after. Background tasks affect timing. The supervisor stops its child below 12% headroom or 1.5 GiB available; this is a precaution, not a guarantee. Avoid concurrent GPU workloads. Logs and model weights are excluded from releases.

### Optional servers

For an existing OpenAI-compatible loopback service (llama-server or an externally configured MLX-VLM/MTP service):

```sh
make download MODEL=promql  # AsyncBuilds Q4_K_M GGUF only
# Separately install llama.cpp and start llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 8080
export MODEL_REVISION=bdcba0284b8fc5506f993adfb67a6d3c75186311
.venv/bin/python models.py run promql-gguf --port 8080 --limit 30
.venv/bin/python models.py probe promql-gguf --port 8080
```

Use the actual server alias and revision. Probes check one image response and one structured call without executing it. They are smoke checks, not proof of capability. Server runs report total latency, not MLX counters. `make download MODEL=mtp` downloads only the pinned drafter; it is not standalone. Configure speculation on the server, not in this runner. No native MTP, ONNX, or integrated vision inference is claimed. The official GGUF listing contained Q8, not a verified 24 GiB Q4 option.

## Distribution

`make release-dry-run` validates and stages four allowlisted folders with SHA256SUMS under `release/`. It performs no uploads. Review them first; no model weights are distributed. Dataset exports use JSONL configurations, with named timestamp/value records instead of heterogeneous Prometheus tuples. Confirm redistribution terms, licensing and account access before publication. Each public action is explicit: `.venv/bin/python release.py --publish-public NAME` where NAME is `O11y-1-Eval`, `PromQL-Repair-10K`, `O11y-1-Lab`, `O11y-1-Mac` (new GitHub repo via gh) or finally `collection` (groups the three HF repos). HF repository creation refuses existing repositories; verify partial uploads manually before retrying. The collection is metadata on the Hub, not a fourth HF repository.
