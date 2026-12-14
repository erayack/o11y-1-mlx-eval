---
title: O11y-1 Lab
emoji: 📈
colorFrom: blue
colorTo: green
license: apache-2.0
sdk: docker
app_port: 7860
pinned: false
tags: [grafana, o11y-1, observability, prometheus, promql, evaluation, sre, webassembly]
models:
- manojm321/o11y-1-flash-4bit-mlx
- Qwen/Qwen2.5-1.5B
- mlx-community/Qwen2.5-0.5B-Instruct-4bit
datasets:
- erayack/O11y-1-Eval
- erayack/PromQL-Repair-10K
short_description: Explore O11y-1 Flash PromQL results on Apple Silicon.
---
# O11y-1 Lab

[v0.2.0 · Evaluation Integrity](https://github.com/erayack/o11y-1-mlx-eval/releases/tag/v0.2.0) · Original code: Apache-2.0. Synthetic datasets by Eray Acikgoz: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Third-party dependencies retain their own licenses.

This independent evaluation of [Grafana Labs’ O11y-1 Flash](https://huggingface.co/grafanalabs/o11y-1-flash) uses [manojm321’s 4-bit MLX conversion](https://huggingface.co/manojm321/o11y-1-flash-4bit-mlx) on an Apple M4 Pro with 24 GiB of unified memory. It does not measure the original BF16 checkpoint, and it is not Grafana’s o11y-bench. No affiliation with Grafana Labs.

**174 of 300 Flash queries matched the reference across all five fixtures (58%).** Of the 292 that executed, 118 returned incorrect results. Eight did not execute. All 30 vector-matching attempts returned empty results. These are 10 repeated templates, not 300 independent scenarios or a measure of general incident response.

In **Model Arena**, use **Flash only** for all recorded Flash cases or **Shared cases** for the 30 tasks also attempted by both Qwen baselines. Each expression is executed across five synthetic traffic patterns. An executable query may return an empty series or the wrong values. The 30 shared cases cover only one service; differences in model size, prompting and training prevent causal conclusions.

**Hardware Explorer** shows three runs per completed context length. Flash completed 8,192 input tokens. The memory guard stopped the 16,384-token attempt. [Reproduce the evaluation locally](https://github.com/erayack/o11y-1-mlx-eval).

**Incident Room** uses 50 synthetic stories, each with four evidence variants. Choose `unknown` if the evidence only suggests a diagnosis. The category and the confirming or withheld signal appear after you check your answer. These are practice cases, not recorded model predictions.

- Run PromQL against five synthetic traffic patterns, investigate incidents and audit panels with [O11y-1 Eval](https://huggingface.co/datasets/erayack/O11y-1-Eval).
- Compare broken and corrected queries from [PromQL Repair 10K](https://huggingface.co/datasets/erayack/PromQL-Repair-10K).
- Review the [recorded Apple Silicon measurements](https://huggingface.co/spaces/erayack/O11y-1-Lab/blob/main/REPORT.md). The Space does not host live model inference or connect to Grafana.

Queries are submitted to the Space server. Do not enter secrets or production data. Uses a local Prometheus Go engine with no remote data sources, six time steps, five worlds, bounded samples and a three-second process deadline.
