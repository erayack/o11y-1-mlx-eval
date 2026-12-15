# O11y-1 MLX Eval

**PromQL v2 · Execution feedback** — [Recorded results](REPORT.md) · [Hugging Face collection](https://huggingface.co/collections/erayack/o11y-1-6b1fe485d20745b6c736bf2b)

**Does seeing query results help?** On 500 PromQL tasks, Flash got 246 right initially, 249 after blind review and 258 after one MCP execution. Feedback fixed 12 first drafts and broke none. Against blind review it gained 14 answers and lost five. [Inspect the protocol](eval_v2/) · [Download traces](artifacts/v2/flash-full.jsonl)

Compare recorded answers from [O11y-1 Flash (4-bit MLX)](https://huggingface.co/manojm321/o11y-1-flash-4bit-mlx) with executable PromQL fixtures, paired incident evidence and dashboard specifications. No model download is needed to explore the lab.

**Flash identified all 100 confirmed causes, but never abstained when confirmation was withheld.** In those 100 matched cases it still named the hidden cause 94 times. The six changed answers were different diagnoses, not `unknown`. None of the 100 pairs passed both sides. This tests compliance with a direct-confirmation rule on public templates, not whether real incidents are inherently unknowable.

**PromQL v1: 292 of 300 queries ran. Only 174 matched the expected results across all five fixtures.** These are ten repeated task templates, not Grafana’s official benchmark.

[Open the live lab](https://huggingface.co/spaces/erayack/O11y-1-Lab) · [Read the results](REPORT.md) · [Inspect the failures](artifacts/flash-notes.md)

**Dashboard JSON: 38/50 exact answers.** On ten malformed panels Flash labeled six correct and returned four correct labels inside JSON rather than the requested bare option. Accepting those wrappers in a separate post-hoc check would give 42/50. No screenshots were supplied.

## What the tests caught

- **PromQL:** 118 expressions ran but disagreed with the reference. One returned an error fraction instead of an SLO burn rate, understating the result by a factor of 1,000.
- **Query repair:** a small adapter fixed two Flash queries and broke 84. [Why we did not ship it](docs/querydoctor.md).
- **Incident diagnosis:** the original tasks leaked when to abstain through line counts and timestamps. [Incident v2](cards/eval.md) pairs confirmations with equally long, inconclusive observations. Model Arena shows each pair side by side, with the changed observation highlighted.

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
