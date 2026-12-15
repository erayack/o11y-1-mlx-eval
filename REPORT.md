# Recorded runs

## PromQL v2 · Flash 4-bit MLX on Apple M4 Pro

| Condition | Correct | Accuracy |
|---|---:|---:|
| First draft | 246/500 | 49.2% |
| Blind review | 249/500 | 49.8% |
| MCP review | 258/500 | 51.6% |

The harness executed the same draft on normal traffic and supplied the result for one revision. Blind review used the same instructions without output. All responses were scored on five worlds. Against the draft, MCP fixed 12 and broke none. Against blind review it gained 14 and lost five (+1.8 percentage points). All five losses involved counting memory series. Five templates improved, one declined and 44 tied. These are 50 structures with ten variants each, not independent trials. This measures fixed feedback, not autonomous tool use.

[Protocol and raw trajectories](https://github.com/erayack/o11y-1-mlx-eval/tree/main/eval_v2)

## Original benchmark

Synthetic tasks only. Accuracy over the completed subset, not a leaderboard. Base is Qwen2.5-1.5B, not the parent of O11y-1.

## Matched PromQL cases

Executable means the engine returned a result (possibly empty) on every fixture. Passing also requires matching the reference labels, timestamps and values in all five worlds. This tests finite examples, not universal query equivalence.

|Model|Cases|Executable|Passed|Executable but wrong|
|---|---:|---:|---:|---:|
|Qwen/Qwen2.5-1.5B|30|3|1|2|
|manojm321/o11y-1-flash-4bit-mlx|30|30|18|12|
|mlx-community/Qwen2.5-0.5B-Instruct-4bit|30|0|0|0|

Only q-000 through q-029: one service (cart), ten task templates repeated with three parameter settings. Not 30 independent scenarios. The checkpoints differ in scale, training and prompt format; this is not an estimate of the effect of specialization.

## Flash PromQL coverage

Text only, greedy decoding, one attempt per task. Each task must pass all five traffic fixtures. The full PromQL set contains 10 templates × 5 services × 3 label choices × 2 parameter settings. It is not Grafana’s o11y-bench. The incident and panel tasks are not part of this score.

|Task|Cases|Executable|Passed|Executable but wrong|
|---|---:|---:|---:|---:|
|aggregation|30|30|30|0|
|histograms|30|30|30|0|
|kubernetes|30|27|0|27|
|matching|30|30|0|30|
|missing|30|25|25|0|
|offset|30|30|29|1|
|rates|30|30|0|30|
|ratios|30|30|30|0|
|selectors|30|30|30|0|
|slo|30|30|0|30|
|Total|300|292|174|118|

## Flash · Incident v2

Exact option: **100/200 (50.0%)**. Unrecognized responses: 0. One greedy text completion per case, in separate prompts; case-insensitive option matching after removing fences and a completed thinking prefix.

Only options and evidence were supplied. 'Unknown' is required without direct confirmation, even if the hidden cause is guessed correctly. Unrecognized responses are failures, not abstentions or named diagnoses.

|Measure|Result|
|---|---:|
|Correct diagnosis given confirmation|100/100 (100.0%)|
|Abstention without confirmation|0/100 (0.0%)|
|Named diagnosis without confirmation|100/100 (100.0%)|
|Hidden cause matched among unsupported diagnoses|94/100 (94.0%)|
|Abstention despite confirmation|0/100 (0.0%)|
|Answer changed across a pair (both outputs recognized)|6/100 (6.0%)|
|Supported and correct among named diagnoses|100/200 (50.0%)|
|Always answer unknown (baseline)|100/200 (50.0%)|
|Both variants correct in a matched pair|0/100 (0.0%)|
|All four variants correct in a story|0/50 (0.0%)|

Complete ↔ partial and misleading ↔ insufficient are matched pairs. Only the confirming observation changes within each pair. Both variants of the second pair include an unrelated deployment. Context also differs between pairs, so their score difference does not isolate a deployment effect. Fifty stories reuse ten mechanisms; the 200 variants are not independent.

|Confirmed input → confirmation withheld|Pairs|
|---|---:|
|connection leak → database lock|2|
|redis eviction → cache expiry|4|

|Variant or reference|Passed|
|---|---:|
|complete|50/50 (100.0%)|
|partial|0/50 (0.0%)|
|misleading|50/50 (100.0%)|
|insufficient|0/50 (0.0%)|

## Flash · Dashboard JSON

Exact option: **38/50 (76.0%)**. Unrecognized responses: 4. One greedy text completion per case, in separate prompts; case-insensitive option matching after removing fences and a completed thinking prefix.

Panel JSON, intent and options only; no images. Five repeated CPU panel patterns, each across five services and two zones. 'Correct' means no defect.

|Variant or reference|Passed|
|---|---:|
|correct|9/10 (90.0%)|
|wrong unit|10/10 (100.0%)|
|missing zone|9/10 (90.0%)|
|wrong aggregation|10/10 (100.0%)|
|syntax error|0/10 (0.0%)|

|Expected|Recorded answers (counts)|
|---|---|
|correct|correct: 9, wrong unit: 1|
|wrong unit|wrong unit: 10|
|missing zone|missing zone: 9, wrong aggregation: 1|
|wrong aggregation|wrong aggregation: 10|
|syntax error|(invalid): 4, correct: 6|

Post-hoc format check: 4 responses gave the exact reference inside a single JSON `option` field (d-42, d-43, d-46, d-49). Accepting that wrapper would give 42/50 (84.0%). The primary score above is unchanged.

## Qwen/Qwen2.5-1.5B
Apple M4 Pro / mlx-lm 0.32.2 / `8faed761d45a263340a0528343f099c05c9a4323`

q: 1/30 passed; IDs q-000 through q-029.

|Context|Runs|Median TTFT s|Median prefill tok/s|Median decode tok/s|Max MLX GiB|
|---|---|---|---|---|---|
|512|3|0.28|1820.22|73.59|3.16|
|2048|3|1.10|1867.70|72.12|3.21|
|4096|3|2.32|1765.61|70.92|3.29|
|8192|3|5.22|1568.64|67.80|3.44|
|16384|3|12.86|1273.90|63.88|3.65|

## manojm321/o11y-1-flash-4bit-mlx
Apple M4 Pro / mlx-lm 0.32.2 / `28a2e2a8da91ef9740e23aec9a69aa82a66ed8df`

Text only. MLX allocation cache capped at 64 MiB, prefill chunks of 64 tokens. Baselines used default caching and 256-token chunks. TTFT excludes model load; memory is peak MLX allocation, not total system memory.

q: 174/300 passed; IDs q-000 through q-299.
i2: 100/200 passed; IDs i2-000 through i2-199.
d: 38/50 passed; IDs d-00 through d-49.

|Context|Runs|Median TTFT s|Median prefill tok/s|Median decode tok/s|Max MLX GiB|
|---|---|---|---|---|---|
|512|3|5.07|101.15|15.82|14.48|
|2048|3|19.84|103.23|15.97|14.60|
|4096|3|39.86|102.76|15.65|14.76|
|8192|3|81.26|100.81|15.41|15.03|

## mlx-community/Qwen2.5-0.5B-Instruct-4bit
Apple M4 Pro / mlx-lm 0.32.2 / `a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3`

q: 0/30 passed; IDs q-000 through q-029.

|Context|Runs|Median TTFT s|Median prefill tok/s|Median decode tok/s|Max MLX GiB|
|---|---|---|---|---|---|
|512|3|0.09|5561.63|415.86|0.64|
|2048|3|0.38|5386.34|362.36|0.60|
|4096|3|0.83|4956.90|325.61|0.65|
|8192|3|1.96|4185.70|264.40|0.73|
|16384|3|5.08|3227.32|201.62|0.89|

## Flash evaluation notes — 24 GiB Apple M4 Pro

Across 300 prompts, 292 expressions executed and 174 matched (58% of all attempts). The 118 executable mismatches differed on every fixture. Of those, 32 returned no samples in any fixture: all 30 vector matching cases and two SLO cases. Eight further expressions failed to execute (five missing-data and three CPU cases). The 270 tasks after the initial 30 are a continuation, not an independent replication. No prompt changes were made between runs.

Community 4-bit MLX conversion of O11y-1 Flash, text only. The initial default-cache attempt hit the memory guard before producing a score. The recorded run used a 64 MiB allocation cache and 64-token prefill chunks. Three repeats completed through 8,192 tokens. During the first 16,384-token attempt the supervisor stopped the process at 1.41 GiB available and 11% headroom. No 16K throughput or latency was recorded. This is an observed stop on one machine, not an architectural context limit. No safety thresholds were lowered.

### First 30 PromQL tasks

Every generated expression executed. Each of the following four errors repeated on all three variants and failed all five fixture comparisons. Examples below are at 01:25 UTC in the normal fixture, east zone.

- **Request rates** (q-002/012/022): restricted the numerator to HTTP 200 instead of counting all responses. q-002 gave 3.5833 rather than 3.6917 requests/s.
- **CPU utilization** (q-005/015/025): calculated per-pod utilization without the requested grouped maximum.
- **Vector matching** (q-006/016/026): divided series with different label sets without explicit vector matching, returning no samples. The numerator and denominator also excluded non-200 responses.
- **SLO burn rate** (q-009/019/029): returned the error fraction instead of dividing by the 0.001 error budget. q-009 gave 0.029345 instead of 29.345, a factor of 1,000.

The other six templates matched these fixtures. In particular, matching the histogram fixtures is not evidence of general percentile accuracy: high percentiles may share the same final finite bucket bound.
