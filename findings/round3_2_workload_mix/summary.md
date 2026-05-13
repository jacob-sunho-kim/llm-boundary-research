# Boundary Map -- round3_2_workload_mix

> _Single-stream tests are not production tests. This measurement framework finds the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

Configs analyzed: 6

## Production boundary verdict per config

| label | in | out | conc | n | req/s | out tok/s | TTFT P99 ms | TPOT mean ms | verdict | reason |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| scenario4_mix_heavy_short | 127 | 64 | 10 | 100 | 3.21 | 205.5 | 594 | 45.0 | 🟢 recommended | P99_TTFT=594ms, TPOT_mean=45.0ms |
| scenario1_short_alone | 127 | 64 | 15 | 200 | 6.86 | 438.8 | 360 | 28.0 | 🟢 recommended | P99_TTFT=360ms, TPOT_mean=28.0ms |
| scenario3_mix_short | 127 | 64 | 15 | 200 | 5.33 | 341.0 | 1532 | 36.4 | 🟢 recommended | P99_TTFT=1532ms, TPOT_mean=36.4ms |
| scenario2_long_alone | 2047 | 256 | 5 | 20 | 0.58 | 147.6 | 1688 | 29.2 | 🟢 recommended | P99_TTFT=1688ms, TPOT_mean=29.2ms |
| scenario3_mix_long | 2047 | 256 | 5 | 20 | 0.49 | 126.1 | 1795 | 34.8 | 🟢 recommended | P99_TTFT=1795ms, TPOT_mean=34.8ms |
| scenario4_mix_heavy_long | 2047 | 256 | 10 | 40 | 0.89 | 226.9 | 3202 | 36.1 | 🟡 degraded | P99_TTFT=3202ms, TPOT_mean=36.1ms |

## Verdict legend (4-tier Boundary Map, reviewer-locked)

- 🟢 **recommended** — P99 TTFT < 2000ms AND TPOT mean ≤ 50ms (interactive production OK)
- 🟡 **degraded** — P99 TTFT in (2000, 8000]ms or TPOT mean in (50, 100]ms (limited use, async/low-SLA OK)
- 🔴 **unfit** — P99 TTFT in (8000, 60000]ms (interactive production unsupported, offline batch only)
- ⚫ **infeasible** — P99 TTFT > 60000ms or TPOT mean > 100ms or P99 TPOT > 500ms or OOM/timeout/hard failure

## Caveats (mandatory for external review)

- This is a **synthetic benchmark** (vLLM bench serve with `--dataset-name random`). Real customer workloads (RAG, code, chat) have different prompt structure, prefix reuse, document chunk patterns, and output length distributions. Customer-specific re-measurement is required.
- Results apply to **1× H100 SXM5 under this specific vLLM configuration only**. Different provider, vLLM version, CUDA driver, quantization, or engine args may produce different results.
- vLLM's **prefix caching is enabled by default** in this run. Workloads with low prefix reuse may show different TTFT than reported here.
- P99 percentiles are computed on the request count shown per config; small sample sizes (n<50) can amplify outlier impact.
- Source label: `measured_by_axcob` (raw vLLM bench JSON + GPU telemetry CSV + run.log retained).

## Detected production boundaries (cross-config)

The analysis flagged the following throughput-ceiling boundaries — adding concurrency past these points increases user latency without raising server throughput. **Cap concurrency at the lower side**:

### Boundary: input=127 output=64 concurrency 15 → 15

- Throughput delta: **-22.3%** (essentially flat)
- P99 TTFT explosion: **4.3×** (360ms → 1532ms)
- **Verdict**: Do not increase concurrency beyond 15 for input=127 output=64 on this hardware. Going to concurrency=15 keeps throughput flat (-22.3%) while P99 TTFT explodes 4.3x (360ms -> 1532ms).

