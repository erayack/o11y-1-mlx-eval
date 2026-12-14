# Running models on Apple Silicon

Run from the repository root after `make setup`. `make doctor` lists cached checkpoints. For a fresh measurement, move the recorded JSONL files out of `artifacts/` first; the runner skips completed requests.

```sh
make download MODEL=small  # pinned MLX 0.5B Instruct
make evaluate MODEL=small N=30
make benchmark MODEL=small
make download MODEL=flash  # ~15 GiB community 4-bit checkpoint
make evaluate MODEL=flash N=300  # skips already recorded rows
make evaluate MODEL=flash SET=incidents N=200
make evaluate MODEL=flash SET=dashboards N=50  # JSON, not image
# On 24 GiB start with the contexts that completed on our machine:
.venv/bin/python -m lab.models run flash --bench --contexts 512,2048,4096,8192
make report
```

`base` is the unadapted Qwen2.5-1.5B completion model, not Grafana's Qwen3.8-27B parent. Base uses a completion prefix and stops after a line or fenced block; chat models use their template with thinking disabled where supported. Greedy decoding, 128-token ceiling. We strip surrounding code fences and a completed thinking prefix, not explanatory prose. Each request is independent. Results are keyed by revision, task, runtime and protocol version; repeat commands resume. Re-run with a fresh artifacts directory for a fresh replicate. The first 30 PromQL tasks cover one service only. Do not extrapolate this sample.

MLX benchmarks use 32 generated tokens maximum and repeated synthetic input at 512/2048/4096/8192/16384 tokens, three runs each. One model load per invocation; first request after load and subsequent warm requests are distinguished, not OS cold-cache measurements. Raw JSONL includes load seconds, TTFT, MLX throughput, MLX peak allocation, process high-water RSS, and macOS memory-pressure headroom before/after. Background tasks affect timing. The supervisor stops its child below 12% headroom or 1.5 GiB available; this is a precaution, not a guarantee. Avoid concurrent GPU workloads. Logs and model weights are excluded from releases.

### Checks without model inference

Run `make worker` and then `.venv/bin/python -m scripts.histogram_probe` with the recorded predictions. Swapping p95 and p99 in each histogram reference changed **0/30** results on the original five fixtures. Both quantiles saturate at the last finite bucket. In a separate world with cumulative bucket increments proportional to 20, 80, 99.5 and 100, **30/30** swaps changed the result. All 30 recorded Flash expressions matched the extra world. This is a sensitivity check, not 30 additional model attempts. The original 174/300 remains a five-fixture score.

`make test` includes five separately authored contrasts (headroom, threshold counts, top-pod identity, memory change and counter resets). The worker must reject the wrong interpretation by result comparison in **each** original world. These checks are outside the scored set.

Incident v2 uses shuffled `i2-` IDs, distinct from the legacy `i-` rows. Use a fresh prediction file, the full set of 200, and aggregate the four variants per story. A short prefix can be unbalanced. The dataset is public; keeping metadata out of prompts does not make it a hidden test.

### Flash choices: incident v2 and dashboard JSON

Run `make report` to regenerate the score tables from `artifacts/predictions.jsonl` without inference. `lab/audit.py` uses the same normalization as the runner. It excludes other checkpoints, rejects duplicates or inconsistent grades, and only emits a detailed task summary once the whole set is available. `make test` checks the recorded MLX request fingerprints against the current rows.

The incident prompt ends with `use unknown without decisive evidence.` It includes only the options and evidence, never the underlying cause, grade or variant. Each version is a fresh prompt. Under this rubric, an unsupported diagnosis is a named option when the reference is `unknown`, not necessarily a factually wrong guess. Invalid responses count as failures and are reported separately. Changed answers are counted only where both outputs are recognized. A successful pair requires the right cause with confirmation and abstention without it. Story accuracy requires both pairs. These are behavior tests, not probability calibration measurements.

The dashboard runner gives Flash the intent, options and the panel JSON including numerical values. No PNG is passed. Report defects separately from the ten correct panels: calling every panel defective can score well on a binary check without identifying the problem. Neither choice score is combined with PromQL execution accuracy.

### Optional servers

For an existing OpenAI-compatible loopback service (llama-server or an externally configured MLX-VLM/MTP service):

```sh
make download MODEL=promql  # AsyncBuilds Q4_K_M GGUF only
# Separately install llama.cpp and start llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 8080
export MODEL_REVISION=bdcba0284b8fc5506f993adfb67a6d3c75186311
.venv/bin/python -m lab.models run promql-gguf --port 8080 --limit 30
.venv/bin/python -m lab.models probe promql-gguf --port 8080
```

Use the actual server alias and revision. Probes check one image response and one structured call without executing it. They are smoke checks, not proof of capability. Server runs report total latency, not MLX counters. `make download MODEL=mtp` downloads only the pinned drafter; it is not standalone. Configure speculation on the server, not in this runner. No native MTP, ONNX, or integrated vision inference is claimed. The official GGUF listing contained Q8, not a verified 24 GiB Q4 option.

[Recorded results](../REPORT.md) · [Flash failure analysis](../artifacts/flash-notes.md)
