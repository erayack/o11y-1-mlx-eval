---
license: cc-by-4.0
language: [en]
tags: [promql, prometheus, observability, sre, code, synthetic, query-repair]
configs:
- config_name: default
  data_files:
  - split: train
    path: train.jsonl
  - split: validation
    path: validation.jsonl
  - split: test
    path: test.jsonl
---
# PromQL Repair 10K

v0.2.0 · Synthetic data by [Eray Acikgoz](https://huggingface.co/erayack) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit the author, link this dataset and the license, and indicate changes. This update clarifies the evaluation protocol; all 10,000 examples are unchanged.

This dataset complements [O11y-1 Eval](https://huggingface.co/datasets/erayack/O11y-1-Eval) for engineers testing PromQL repair in observability workflows. The examples come from deterministic templates, not [Grafana Labs’ O11y-1 Flash](https://huggingface.co/grafanalabs/o11y-1-flash).

[Try Query Doctor in the interactive lab](https://huggingface.co/spaces/erayack/O11y-1-Lab). The Space includes the [Prometheus worker and fixtures](https://huggingface.co/spaces/erayack/O11y-1-Lab/blob/main/main.go).

10,000 synthetic instruction / expression pairs. Input: intent + broken_query. Target: correct_query. Do not supply mutation labels or validation metadata. Service, grouping and window parameters vary systematically. Ten template families each have 1,000 distinct canonical targets. There are not 10,000 independent reasoning patterns.

* Train: syntax, aggregation, grouping, rate, denominator, matcher, window and unchanged (8,000).
* Validation: vector matching (1,000). Test: histogram aggregation (1,000).
* This measures held-out family transfer, not a balanced estimate of deployment accuracy.

Template mutations are checked by the Prometheus parser and execution engine. Every target executes on five fixtures. Invalid expressions fail parsing or vector matching; other changed expressions must differ on at least one fixture. The unchanged controls require exact agreement. fixture_count refers to reference worlds, not successful invalid-query executions.

## Reporting repairs

Report fixes on faulty inputs and regressions on valid inputs separately. An unchanged input is a control, not an invitation to rewrite. The public validation and test families do not contain unchanged controls; create independent preservation tests for deployment decisions. [Toolkit and evaluation notes](https://github.com/erayack/o11y-1-mlx-eval).

Metrics: cpu_cores and cpu_limit in cores, memory_bytes, http_total by code (200 or 500), duration_seconds_bucket by le. Common labels: service, zone, cluster and pod. One-minute scrape cadence. Synthetic only; no Grafana affiliation or production safety guarantee.
