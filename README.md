# O11y-1 MLX Eval

**v0.2.0 · Evaluation Integrity** — [Release notes](https://github.com/erayack/o11y-1-mlx-eval/releases/tag/v0.2.0) · [Hugging Face collection](https://huggingface.co/collections/erayack/o11y-1-6b1fe485d20745b6c736bf2b)

Run PromQL against synthetic telemetry and compare the results with recorded answers from [O11y-1 Flash (4-bit MLX)](https://huggingface.co/manojm321/o11y-1-flash-4bit-mlx). No model download is needed to explore the lab.

**292 of 300 queries ran. Only 174 matched the expected results across all five fixtures.** These are ten repeated task templates, not Grafana’s official benchmark.

[Open the live lab](https://huggingface.co/spaces/erayack/O11y-1-Lab) · [Read the results](REPORT.md) · [Inspect the failures](artifacts/flash-notes.md)

## What the tests caught

- **PromQL:** 118 expressions ran but disagreed with the reference. One returned an error fraction instead of an SLO burn rate, understating the result by a factor of 1,000.
- **Query repair:** a small adapter fixed two Flash queries and broke 84. [Why we did not ship it](docs/querydoctor.md).
- **Incident diagnosis:** the original tasks leaked when to abstain through line counts and timestamps. [Incident v2](cards/eval.md) pairs confirmations with equally long, inconclusive observations. This is a dataset correction, not a new model score.

[Run the percentile sensitivity check](docs/benchmarking.md#checks-without-model-inference) · [Cite the toolkit](CITATION.cff)

## Run locally

On Apple Silicon, install Go 1.23.6+, Node.js 24 with npm, and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/erayack/o11y-1-mlx-eval.git
cd o11y-1-mlx-eval
make setup && make serve
```

Open [localhost:18762](http://127.0.0.1:18762).

[Run a benchmark](docs/benchmarking.md) · [Develop and test](docs/development.md) · [Evaluation data](cards/eval.md) · [Repair data](cards/repair.md)

## Licensing

Original source code: [Apache-2.0](LICENSE). The synthetic datasets in `datasets/` are by Eray Acikgoz and licensed under [CC BY 4.0](datasets/LICENSE). Credit the creator, link the source and license, and indicate changes. The licenses do not cover third-party models or grant rights to Grafana trademarks. Bundled dependencies retain their [own terms](THIRD_PARTY_NOTICES.txt).
