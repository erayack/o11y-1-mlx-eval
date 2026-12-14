# QueryDoctor: two repairs, 84 regressions

Replacing every recorded Flash expression with a small model's proposal reduced the number matching the reference from **174 to 92 out of 300**. We did not deploy or release the adapter. The Lab's Query Doctor uses template examples, not this model.

## What changed?

| Outcome on the original five Prometheus fixtures | Queries |
|---|---:|
| Correct, preserved verbatim | 70 |
| Correct, rewritten and still matching | 20 |
| Correct, broken by the proposal | 84 |
| Incorrect, fixed | 2 |
| Incorrect, still incorrect | 124 |

The repair rate was 2/126 (1.6%). The regression rate was 84/174 (48.3%). Both repairs, `q-095` and `q-215`, were already executable. Restricting edits to the eight expressions that failed execution fixed none. If preservation requires byte-for-byte identity rather than matching fixture results, the adapter passes only 72/300: 70 unchanged successes plus two fixes.

## Why synthetic validation was misleading

We trained a rank-8 LoRA on the local 4-bit Qwen2.5-0.5B-Instruct checkpoint for 600 updates, batch size 2, learning rate 0.0001, using the last eight layers. This pilot used **a separate 16,200-row bank**, not the published PromQL Repair 10K dataset. It contained 12,600 training rows and 1,800 each for validation and test. Four training compositions were inspired by the first 30 Flash cases, so transfer to the Flash bank is a development diagnostic, not a blind test.

| Validation sample (20 groups of five) | Base | Adapter |
|---|---:|---:|
| Faulty expressions repaired | 0/80 | 42/80 |
| Controls preserved verbatim | 1/20 | 15/20 |
| Total | 1/100 | 57/100 |

Synthetic validation requires unchanged controls to stay verbatim. Flash's 92/300 instead measures execution agreement, allowing equivalent rewrites. The inputs and scoring rules differ, so these percentages should not be compared as a single accuracy trend.

We replayed 500 saved proposals through the local Prometheus worker: two validation samples of 100 and all 300 transfers. This checks scoring, not training reproducibility. The training bank, responses and adapter are not part of the release. Adapter SHA-256: `f5f1f4c7ded744c54ea622c26532e702dfc060a287caa3fe600531434e86a877`.

**Next test:** evaluate the decision to edit separately from generating the edit. Measure regressions on independently authored correct queries, including equivalent rewrites, before considering automatic replacement.
