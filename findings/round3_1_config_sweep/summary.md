# AXCOB Boundary Map -- h100_round3_configsweep_20260512

> _Single-stream tests are not production tests. AXCOB measures the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

Configs analyzed: 12

## Production boundary verdict per config

| label | in | out | conc | n | req/s | out tok/s | TTFT P99 ms | TPOT mean ms | verdict | reason |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| baseline_in8192_c4 | 8191 | 256 | 4 | 20 | 0.34 | 86.2 | 4648 | 33.5 | 🟡 degraded | P99_TTFT=4648ms, TPOT_mean=33.5ms |
| seqs16_in8192_c4 | 8191 | 256 | 4 | 20 | 0.34 | 86.2 | 4664 | 34.8 | 🟡 degraded | P99_TTFT=4664ms, TPOT_mean=34.8ms |
| seqs256_in8192_c4 | 8191 | 256 | 4 | 20 | 0.34 | 86.2 | 4659 | 33.5 | 🟡 degraded | P99_TTFT=4659ms, TPOT_mean=33.5ms |
| tokens2048_in8192_c4 | 8191 | 256 | 4 | 20 | 0.32 | 82.0 | 4871 | 38.9 | 🟡 degraded | P99_TTFT=4871ms, TPOT_mean=38.9ms |
| baseline_in8192_c16 | 8191 | 256 | 16 | 20 | 0.34 | 86.4 | 40091 | 36.6 | 🔴 unfit | P99_TTFT=40091ms, TPOT_mean=36.6ms |
| seqs16_in8192_c16 | 8191 | 256 | 16 | 20 | 0.34 | 86.5 | 40065 | 36.6 | 🔴 unfit | P99_TTFT=40065ms, TPOT_mean=36.6ms |
| seqs256_in8192_c16 | 8191 | 256 | 16 | 20 | 0.34 | 86.4 | 40093 | 36.6 | 🔴 unfit | P99_TTFT=40093ms, TPOT_mean=36.6ms |
| tokens2048_in8192_c16 | 8191 | 256 | 16 | 20 | 0.32 | 83.0 | 41504 | 39.8 | 🔴 unfit | P99_TTFT=41504ms, TPOT_mean=39.8ms |
| baseline_in8192_c32 | 8191 | 256 | 32 | 20 | 0.34 | 86.4 | 51937 | 36.6 | 🔴 unfit | P99_TTFT=51937ms, TPOT_mean=36.6ms |
| seqs16_in8192_c32 | 8191 | 256 | 32 | 20 | 0.34 | 86.4 | 51920 | 36.6 | 🔴 unfit | P99_TTFT=51920ms, TPOT_mean=36.6ms |
| seqs256_in8192_c32 | 8191 | 256 | 32 | 20 | 0.34 | 86.3 | 51962 | 36.6 | 🔴 unfit | P99_TTFT=51962ms, TPOT_mean=36.6ms |
| tokens2048_in8192_c32 | 8191 | 256 | 32 | 20 | 0.32 | 82.9 | 53570 | 39.8 | 🔴 unfit | P99_TTFT=53571ms, TPOT_mean=39.8ms |

## Verdict legend (AXCOB 4-tier Boundary Map, reviewer-locked)

- 🟢 **recommended** — P99 TTFT < 2000ms AND TPOT mean ≤ 50ms (interactive production OK)
- 🟡 **degraded** — P99 TTFT in (2000, 8000]ms or TPOT mean in (50, 100]ms (limited use, async/low-SLA OK)
- 🔴 **unfit** — P99 TTFT in (8000, 60000]ms (interactive production unsupported, offline batch only)
- ⚫ **infeasible** — P99 TTFT > 60000ms or TPOT mean > 100ms or P99 TPOT > 500ms or OOM/timeout/hard failure

## Caveats (mandatory for external review)

- This is a **synthetic benchmark** (vLLM bench serve with `--dataset-name random`). Real customer workloads (RAG, code, chat) have different prompt structure, prefix reuse, document chunk patterns, and output length distributions. Customer-specific re-measurement is required.
- Results apply to **1× H100 SXM5 under this specific vLLM configuration only**. Different provider, vLLM version, CUDA driver, quantization, or engine args may produce different results.
- vLLM's **prefix caching is enabled by default** in this run. Workloads with low prefix reuse may show different TTFT than reported here.
- P99 percentiles are computed on the request count shown per config; small sample sizes (n<50) can amplify outlier impact.
- AXCOB source label: `measured_by_axcob` (raw vLLM bench JSON + GPU telemetry CSV + run.log retained).

## Detected production boundaries (cross-config)

(no throughput-ceiling boundaries detected in this corpus)

