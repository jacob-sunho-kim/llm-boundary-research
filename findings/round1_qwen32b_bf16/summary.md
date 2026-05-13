# AXCOB Boundary Map -- h100_round1_qwen32b_20260512

> _Single-stream tests are not production tests. AXCOB measures the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

Configs analyzed: 8

## Production boundary verdict per config

| label | in | out | conc | n | req/s | out tok/s | TTFT P99 ms | TPOT mean ms | verdict | reason |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| short_c1 | 128 | 64 | 1 | 100 | 0.64 | 41.2 | 41 | 24.0 | 🟢 recommended | P99_TTFT=41ms, TPOT_mean=24.0ms -- interactive UX OK |
| short_c4 | 128 | 64 | 4 | 100 | 2.53 | 161.6 | 138 | 24.3 | 🟢 recommended | P99_TTFT=138ms, TPOT_mean=24.3ms -- interactive UX OK |
| short_c16 | 128 | 64 | 16 | 100 | 5.97 | 382.2 | 89 | 38.2 | 🟢 recommended | P99_TTFT=89ms, TPOT_mean=38.2ms -- interactive UX OK |
| short_c64 | 128 | 64 | 64 | 100 | 27.06 | 1731.7 | 229 | 26.8 | 🟢 recommended | P99_TTFT=229ms, TPOT_mean=26.7ms -- interactive UX OK |
| long_c1 | 2048 | 256 | 1 | 50 | 0.16 | 40.2 | 231 | 24.1 | 🟢 recommended | P99_TTFT=231ms, TPOT_mean=24.1ms -- interactive UX OK |
| long_c4 | 2048 | 256 | 4 | 50 | 0.54 | 137.8 | 814 | 25.5 | 🟢 recommended | P99_TTFT=814ms, TPOT_mean=25.5ms -- interactive UX OK |
| long_c16 | 2048 | 256 | 16 | 50 | 1.35 | 346.5 | 3248 | 32.3 | 🟡 unsafe | P99_TTFT=3247ms, TPOT_mean=32.3ms -- async-only |
| long_c64 | 2048 | 256 | 64 | 50 | 1.56 | 399.1 | 24971 | 35.9 | 🔴 infeasible | P99_TTFT=24971ms, TPOT_mean=35.9ms -- interactive unfit |

## Verdict legend (AXCOB 3-tier Boundary Map)

- 🟢 **recommended** — P99 TTFT < 2000ms AND TPOT mean ≤ 50ms (interactive production OK)
- 🟡 **unsafe** — P99 TTFT in [2000, 8000]ms or TPOT mean in (50, 100]ms (async UX only)
- 🔴 **infeasible** — P99 TTFT > 8000ms or TPOT mean > 100ms or P99 TPOT > 500ms or OOM (interactive production unfit)

## Detected production boundaries (cross-config)

(no throughput-ceiling boundaries detected in this corpus)

