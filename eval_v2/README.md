# O11y-1 Eval · PromQL v2

Does seeing the result of a query help a model fix it, beyond just trying again?

[Recorded trajectories](../artifacts/v2/flash-full.jsonl) · [Scores and transitions](../artifacts/v2/flash-full-report.json) · [Dataset](https://huggingface.co/datasets/erayack/O11y-1-Eval/tree/main/v2)

Flash 4-bit MLX matched 246/500 drafts, 249/500 blind reviews and 258/500 MCP reviews. Compared with blind review, MCP improved five templates, tied 44 and lost one. All five individual losses were on the pod-count template. These are descriptive results, not evidence of a general advantage.

500 synthetic PromQL tasks: 50 operator/function structures × 5 services × 2 groupings. A structure ignores metric names, labels, constants, grouping and range lengths. Variants are **not** independent samples. This is not a held-out test against v1 or the public repair corpus.

## Reproduce

Run from the project root with the existing Go toolchain and project Python environment. The builder and scorer need no model. The stdio test uses the MCP SDK. MLX runs use only cached checkpoints.

```sh
uv pip install 'mcp==1.30.0'
mkdir -p work/v2
CGO_ENABLED=0 go build -trimpath -o work/v2/worker .
CGO_ENABLED=0 go build -trimpath -o work/v2/shape ./cmd/queryshape
.venv/bin/python -m eval_v2.build
.venv/bin/python -m eval_v2.checks -v
# Replay the published run without inference, including every tool observation:
.venv/bin/python -m eval_v2.export
# Optional fresh pilot on Apple Silicon:
.venv/bin/python -m eval_v2.run flash
.venv/bin/python -m eval_v2.report --partial work/v2/flash-pilot.jsonl
```

Default: a fixed, purposive 10-task pilot, not a leaderboard. `--full` runs all 500, writing `work/v2/flash-full.jsonl`. Re-run to resume completed triples. Keep pilot and full runs separate. The Mac memory guard and inference lock still apply.

## Protocol

- **Draft:** one greedy response, up to 128 tokens, thinking off.
- **Blind:** review that draft in a fresh prompt without execution output, same budget.
- **MCP:** review the same draft with one actual `query_range` result via stdio. Same revision instructions and budget. The harness invokes the tool, not the model. This measures fixed execution feedback, not autonomous investigation.

The tool executes only on normal telemetry, showing at most eight series and six timestamps, values rounded to six significant digits. No reference, score or other world is returned. A trajectory stores the exact prompts, answers, call, observation, model revision and timing. Tool transport failures abort rather than count as wrong answers.

Grading runs full-precision queries on normal, reset, scrape-loss, burst and missing-pod worlds. Labels and timestamps must match exactly; values use rtol 1e-6 and atol 1e-9. Finite fixtures cannot prove semantic equivalence. The 570 executable contrasts in `mutants.jsonl` are regression checks, not additional tasks. Histogram p95 and p99 lie inside the last finite bucket; swapping them, dropping rate or returning 1 fails in every world. Zone and cluster groups always contain multiple pods.

## External results

Send only `work/v2/tasks.jsonl` and the SHA-256 of `work/v2/manifest.json` to a generator. Do not send `keys.jsonl` or `mutants.jsonl`. Return one JSON line per task:

```json
{"dataset":"<manifest SHA-256>","id":"<task id>","model":"org/model","revision":"<commit>","condition":"draft","response":"<raw model output>"}
```

```sh
.venv/bin/python -m eval_v2.report external.jsonl work/v2/flash-full.jsonl > work/v2/comparison.json
```

All answers are locally rescored. Every run must cover exactly the same IDs. Missing IDs require `--partial`; unknown, duplicate or wrong-version records fail. The report includes per-task outcomes, pooled accuracy, equal-weight template means, fixes, regressions and template deltas. Compare **blind → MCP** to isolate the contribution of feedback. Report inference settings separately for external models. V1 scores cannot be imported as v2 predictions.
