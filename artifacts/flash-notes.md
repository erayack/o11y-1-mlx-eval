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
