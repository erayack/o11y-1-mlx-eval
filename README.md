# O11y-1 Mac

Run PromQL against synthetic telemetry and compare the results with recorded answers from [O11y-1 Flash (4-bit MLX)](https://huggingface.co/manojm321/o11y-1-flash-4bit-mlx). No model download is needed to explore the lab.

**292 of 300 queries ran. Only 174 matched the expected results across all five fixtures.** These are ten repeated task templates, not Grafana’s official benchmark.

[Open the live lab](https://huggingface.co/spaces/erayack/O11y-1-Lab) · [Read the results](REPORT.md) · [Inspect the failures](artifacts/flash-notes.md)

## Run locally

On Apple Silicon, install Go 1.23.6+, Node.js 24 with npm, and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/erayack/O11y-1-Mac.git
cd O11y-1-Mac
make setup && make serve
```

Open [localhost:18762](http://127.0.0.1:18762).

[Run a benchmark](docs/benchmarking.md) · [Develop and test](docs/development.md) · [Evaluation data](cards/eval.md) · [Repair data](cards/repair.md)
