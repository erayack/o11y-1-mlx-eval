---
license: cc-by-4.0
language: [en]
tags: [grafana, o11y-1, observability, prometheus, promql, evaluation, sre, synthetic]
configs:
- config_name: queries
  default: true
  data_files:
  - split: test
    path: queries.jsonl
- config_name: incidents
  data_files:
  - split: test
    path: incidents.jsonl
- config_name: dashboards
  data_files:
  - split: test
    path: dashboards.jsonl
---
# O11y-1 Eval

v0.2.0 · Synthetic data by [Eray Acikgoz](https://huggingface.co/erayack) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit the author, link this dataset and the license, and indicate changes. This release replaces the incident cases only.

550 synthetic tasks for evaluating observability models such as [Grafana Labs’ O11y-1 Flash](https://huggingface.co/grafanalabs/o11y-1-flash). This independent dataset is not Grafana’s [o11y-bench](https://github.com/grafana/o11y-bench) and contains no production or model-generated telemetry.

[Explore the tasks in O11y-1 Lab](https://huggingface.co/spaces/erayack/O11y-1-Lab) · [Companion PromQL repair dataset](https://huggingface.co/datasets/erayack/PromQL-Repair-10K)

* **queries**: 300 English tasks, 10 categories × 5 services × 3 groupings × 2 parameter settings. Prompt with schema and intent only. Execute against the five fixed synthetic worlds in the companion Go worker. Each series has labels and samples (Unix seconds and string-encoded values). Require exact labels and timestamps and compare all values with relative tolerance 1e-6, absolute 1e-9. Empty results count only where expected. Matching finite fixtures is not proof of equivalence. In particular, p95 and p99 can both saturate at the last finite histogram bucket. A separate `--histogram-probe` diagnostic in the toolkit tests this distinction; it is not part of the original score.
* **incidents (v2)**: 10 mechanisms × 5 services × 4 variants. Supply **only** `options` and `evidence`, with the instruction to return one option or `unknown` without direct confirmation. Require exact option, case-insensitive. Never include the other fields in the prompt. Report accuracy on confirmed cases and abstentions separately, plus the fraction of stories with all four variants correct.
* **dashboards**: 50 single-panel specification audits. Supply intent and options with either dashboard JSON or the base64 PNG, and disclose modality. These are Pillow-rendered synthetic panels, not Grafana screenshots or importable dashboards.

## Incident revision

The original 200 cases leaked the binary decision to abstain: counting evidence lines or checking for a final 12:09 timestamp was sufficient. Do not pool those results with v2 (`i2-` IDs). The query and panel sets are unchanged.

Each story has two pairs: complete / partial and misleading / insufficient. The latter pair includes an unrelated deployment in both versions. Within each pair, only one observation changes: direct confirmation versus a plausible but inconclusive alternative. Options, timestamps, latency series, line lengths and word counts match. Both old shortcut rules now score **50%** on the binary decision; this does not establish immunity to template memorization. Group by `story` and hold out whole mechanisms for transfer experiments. No new model results are claimed here.

[Source, checks and versioned releases](https://github.com/erayack/o11y-1-mlx-eval). Pin a Hub commit when reporting results.

All tasks are public and templated. Do not infer real-world incident accuracy or generalize to unseen schemas. [Open the lab](https://huggingface.co/spaces/erayack/O11y-1-Lab) or use the [Go worker and fixtures](https://huggingface.co/spaces/erayack/O11y-1-Lab/blob/main/main.go) in the Space source. The kit uses Prometheus wire-format value pairs; this export uses named timestamp/value fields for Arrow compatibility.
