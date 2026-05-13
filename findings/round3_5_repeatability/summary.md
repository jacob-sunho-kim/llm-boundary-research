# Boundary Map -- round3_5_repeatability

> _Single-stream tests are not production tests. This measurement framework finds the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

Configs analyzed: 6

## Production boundary verdict per config

| label | in | out | conc | n | req/s | out tok/s | TTFT P99 ms | TPOT mean ms | verdict | reason |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| ctx8k_c4_trial1 | 8191 | 256 | 4 | 20 | 0.34 | 86.2 | 4654 | 33.1 | 🟡 degraded | P99_TTFT=4653ms, TPOT_mean=33.1ms |
| ctx8k_c4_trial2 | 8191 | 256 | 4 | 20 | 0.34 | 86.3 | 4568 | 33.5 | 🟡 degraded | P99_TTFT=4568ms, TPOT_mean=33.5ms |
| ctx8k_c4_trial3 | 8191 | 256 | 4 | 20 | 0.34 | 86.2 | 4562 | 33.5 | 🟡 degraded | P99_TTFT=4562ms, TPOT_mean=33.5ms |
| ctx8k_c16_trial1 | 8191 | 256 | 16 | 20 | 0.34 | 86.4 | 40066 | 36.6 | 🔴 unfit | P99_TTFT=40065ms, TPOT_mean=36.6ms |
| ctx8k_c16_trial2 | 8191 | 256 | 16 | 20 | 0.34 | 86.4 | 40079 | 36.6 | 🔴 unfit | P99_TTFT=40079ms, TPOT_mean=36.6ms |
| ctx8k_c16_trial3 | 8191 | 256 | 16 | 20 | 0.34 | 86.3 | 40105 | 36.6 | 🔴 unfit | P99_TTFT=40105ms, TPOT_mean=36.6ms |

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

### Boundary: input=8191 output=256 concurrency 4 → 16

- Throughput delta: **+0.2%** (essentially flat)
- P99 TTFT explosion: **8.8×** (4562ms → 40066ms)
- **Verdict**: Do not increase concurrency beyond 4 for input=8191 output=256 on this hardware. Going to concurrency=16 keeps throughput flat (+0.2%) while P99 TTFT explodes 8.8x (4562ms -> 40066ms).

