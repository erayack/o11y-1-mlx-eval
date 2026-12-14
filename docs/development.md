# Development

Start with the [quick start](../README.md). Run all commands from the repository root.

| Path | Purpose |
| --- | --- |
| [apps/web](../apps/web/) | React UI, browser worker and Playwright smoke tests |
| [lab](../lab/) | FastAPI, deterministic fixtures, scoring and local inference |
| [main.go](../main.go) and [browser_js.go](../browser_js.go) | Prometheus engine and WebAssembly bridge |
| [datasets](../datasets/) and [artifacts](../artifacts/) | Inputs, recorded predictions and hardware runs |
| [tests](../tests/) | API, score verification and dataset replay |
| [scripts](../scripts/) and [cards](../cards/) | Release packaging and Hugging Face descriptions |
| [requirements](../requirements/) | Mac and container dependency pins |

## Local server and browser build

`make docker && docker run --rm --memory=1g --cpus=2 -p 127.0.0.1:18762:7860 o11y-lab:local`. The public HF Static Space uses the same engine compiled to WebAssembly. `make static-space` stages the public version in `static-space/` after the Docker dry run. Queries in that version stay in a browser Web Worker; the optional Docker version serves FastAPI on port 7860. The bundled CPU app executes user queries locally on synthetic series and displays recorded answers. It never runs a submitted query against a real Prometheus server. Don't put secrets in a URL. Apply ingress request limits when operating publicly.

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

Set `REQUIRE_AUDIT=1 REQUIRE_FLASH=1` when running the browser smoke test against a full release. In addition to the PromQL and hardware checks, this exercises the incident comparison, both ends of the 100-pair selector, and the 50 JSON cases on desktop and mobile. Static and local catalogs derive their choice metrics from the same scorer in `lab/audit.py`.

Generation uses fixed enumeration and per-story random seeds. `main.go` supplies 90 minutes of minute samples, 5 services × 4 pods, using Prometheus Go v0.302.1. Worlds: normal, one pod index resetting per service, periodic lost scrapes, burst, absent pod index 3. Evaluate 01:25–01:30 UTC on 1970-01-01. No subqueries. Each API request gets a fresh worker; two workers maximum, 768-byte expression limit, 100k samples per evaluation, one-second evaluation timeout and three-second parent deadline. `GOMEMLIMIT` is a soft bound, not an OS sandbox.

See [evaluation](../cards/eval.md) and [repair](../cards/repair.md) for prompts, splits and limitations. Repairs use template edits, then parser canonicalization and executable rejection tests, not general AST rewriting. 50 incident stories reuse ten causal mechanisms; partial evidence may strongly suggest a cause without satisfying the direct-confirmation rubric. Panel JSON is a simplified specification. Neither the data nor the scores demonstrate production reliability.

## Release packaging

`make release-dry-run` validates and stages four allowlisted folders with SHA256SUMS under `release/`. It performs no uploads. Review them first; no model weights are distributed. Dataset exports use JSONL configurations, with named timestamp/value records instead of heterogeneous Prometheus tuples. Confirm redistribution terms, licensing and account access before publication. `release/O11y-1-Mac` is the legacy local staging name for [o11y-1-mlx-eval](https://github.com/erayack/o11y-1-mlx-eval). The bootstrap publisher creates repositories; it is **not** an update command. For updates, review diffs against the existing repositories and preserve their history. The static Space is built from `static-space/`, not the Docker staging folder.
