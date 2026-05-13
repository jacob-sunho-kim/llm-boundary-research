# AXCOB Boundary Map -- h100_round2_llama70b_20260512

> _Single-stream tests are not production tests. AXCOB measures the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

Configs analyzed: 11

## Production boundary verdict per config

| label | in | out | conc | n | req/s | out tok/s | TTFT P99 ms | TPOT mean ms | verdict | reason |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| ctx1k_c1 | 1023 | 256 | 1 | 50 | 0.14 | 37.1 | 162 | 26.5 | 🟢 recommended | P99_TTFT=162ms, TPOT_mean=26.5ms |
| ctx1k_c4 | 1023 | 256 | 4 | 50 | 0.51 | 131.5 | 623 | 27.5 | 🟢 recommended | P99_TTFT=623ms, TPOT_mean=27.5ms |
| ctx1k_c16 | 1023 | 256 | 16 | 50 | 1.26 | 321.4 | 5458 | 30.9 | 🟡 degraded | P99_TTFT=5458ms, TPOT_mean=30.9ms |
| ctx1k_c64 | 1023 | 256 | 64 | 50 | 2.12 | 541.9 | 15625 | 40.5 | 🔴 unfit | P99_TTFT=15625ms, TPOT_mean=40.5ms |
| ctx8k_c1 | 8191 | 256 | 1 | 30 | 0.12 | 31.8 | 1170 | 27.0 | 🟢 recommended | P99_TTFT=1170ms, TPOT_mean=27.0ms |
| ctx8k_c4 | 8191 | 256 | 4 | 30 | 0.32 | 83.0 | 4607 | 32.9 | 🟡 degraded | P99_TTFT=4607ms, TPOT_mean=32.9ms |
| ctx8k_c16 | 8191 | 256 | 16 | 30 | 0.33 | 83.2 | 40113 | 37.0 | 🔴 unfit | P99_TTFT=40113ms, TPOT_mean=37.0ms |
| ctx28k_c1 | 28671 | 256 | 1 | 20 | 0.08 | 20.4 | 5362 | 28.3 | 🟡 degraded | P99_TTFT=5362ms, TPOT_mean=28.3ms |
| ctx28k_c4 | 28671 | 256 | 4 | 20 | 0.08 | 20.5 | 42752 | 28.3 | 🔴 unfit | P99_TTFT=42752ms, TPOT_mean=28.3ms |
| ctx28k_oom_c16 | 28671 | 256 | 16 | 10 | 0.08 | 20.5 | 116573 | 28.3 | ⚫ infeasible | P99_TTFT=116573ms, TPOT_mean=28.3ms |
| ctx28k_oom_c32 | 28671 | 256 | 32 | 10 | 0.08 | 20.5 | 116485 | 28.3 | ⚫ infeasible | P99_TTFT=116485ms, TPOT_mean=28.3ms |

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

AXCOB flagged the following throughput-ceiling boundaries — adding concurrency past these points increases user latency without raising server throughput. **Cap concurrency at the lower side**:

### Boundary: input=8191 output=256 concurrency 4 → 16

- Throughput delta: **+0.2%** (essentially flat)
- P99 TTFT explosion: **8.7×** (4607ms → 40113ms)
- **Verdict**: Do not increase concurrency beyond 4 for input=8191 output=256 on this hardware. Going to concurrency=16 keeps throughput flat (+0.2%) while P99 TTFT explodes 8.7x (4607ms -> 40113ms).

### Boundary: input=28671 output=256 concurrency 1 → 4

- Throughput delta: **+0.5%** (essentially flat)
- P99 TTFT explosion: **8.0×** (5362ms → 42752ms)
- **Verdict**: Do not increase concurrency beyond 1 for input=28671 output=256 on this hardware. Going to concurrency=4 keeps throughput flat (+0.5%) while P99 TTFT explodes 8.0x (5362ms -> 42752ms).

### Boundary: input=28671 output=256 concurrency 4 → 16

- Throughput delta: **+0.0%** (essentially flat)
- P99 TTFT explosion: **2.7×** (42752ms → 116573ms)
- **Verdict**: Do not increase concurrency beyond 4 for input=28671 output=256 on this hardware. Going to concurrency=16 keeps throughput flat (+0.0%) while P99 TTFT explodes 2.7x (42752ms -> 116573ms).

