---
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

550 synthetic tasks for evaluating observability models such as [Grafana Labs’ O11y-1 Flash](https://huggingface.co/grafanalabs/o11y-1-flash). This independent dataset is not Grafana’s [o11y-bench](https://github.com/grafana/o11y-bench) and contains no production or model-generated telemetry.

[Explore the tasks in O11y-1 Lab](https://huggingface.co/spaces/erayack/O11y-1-Lab) · [Companion PromQL repair dataset](https://huggingface.co/datasets/erayack/PromQL-Repair-10K)

* **queries**: 300 English tasks, 10 categories × 5 services × 3 groupings × 2 parameter settings. Prompt with schema and intent only. Execute against the five fixed synthetic worlds in the companion Go worker. Each series has labels and samples (Unix seconds and string-encoded values). Require exact labels and timestamps and compare all values with relative tolerance 1e-6, absolute 1e-9. Empty results count only where expected. Matching finite fixtures is not proof of equivalence.
* **incidents**: 10 mechanisms × 5 services × 4 evidence variants. Prompt with options and evidence only. Require exact option, case-insensitive. The rubric requires direct confirmation, not just the likeliest explanation. Do not pass category, id, reference, cause or decisive evidence fields to the model. Aggregate by story; variants are not independent.
* **dashboards**: 50 single-panel specification audits. Supply intent and options with either dashboard JSON or the base64 PNG, and disclose modality. These are Pillow-rendered synthetic panels, not Grafana screenshots or importable dashboards.

All tasks are public and templated. Do not infer real-world incident accuracy or generalize to unseen schemas. [Open the lab](https://huggingface.co/spaces/erayack/O11y-1-Lab) or use the [Go worker and fixtures](https://huggingface.co/spaces/erayack/O11y-1-Lab/blob/main/main.go) in the Space source. The kit uses Prometheus wire-format value pairs; this export uses named timestamp/value fields for Arrow compatibility.
