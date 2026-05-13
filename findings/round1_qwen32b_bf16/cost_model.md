# AXCOB Cost Model -- h100_round1_qwen32b_20260512

> _Cost per token is the same at the throughput ceiling, but UX collapses. Adding concurrency past the boundary wastes money on bad UX without economic gain._

Hardware: `spheron_h100_sxm5_dedicated` @ **$3.70/hour**

## Cost per 1M tokens by config

| label | input | output | conc | out tok/s | $ / 1M out tokens | $ / 1M total tokens | P99 TTFT ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| short_c1 | 128 | 64 | 1 | 41.2 | $24.947 | $8.316 | 41 |
| short_c4 | 128 | 64 | 4 | 161.6 | $6.359 | $2.120 | 138 |
| short_c16 | 128 | 64 | 16 | 382.2 | $2.689 | $0.896 | 89 |
| short_c64 | 128 | 64 | 64 | 1731.7 | $0.594 | $0.198 | 229 |
| long_c1 | 2048 | 256 | 1 | 40.2 | $25.559 | $2.840 | 231 |
| long_c4 | 2048 | 256 | 4 | 137.8 | $7.458 | $0.829 | 814 |
| long_c16 | 2048 | 256 | 16 | 346.5 | $2.966 | $0.330 | 3247 |
| long_c64 | 2048 | 256 | 64 | 399.1 | $2.575 | $0.286 | 24971 |

## Throughput-ceiling cost analysis

Adjacent concurrency levels with same throughput but higher latency = wasted concurrency cost.

| workload | from c → to c | cost/token change | P99 TTFT change | verdict |
|---|---|---:|---:|---|
| in=128 out=64 | c1 → c4 | -74.5% | +236.6% | 🟢 better cost efficiency |
| in=128 out=64 | c4 → c16 | -57.7% | -35.5% | 🟢 better cost efficiency |
| in=128 out=64 | c16 → c64 | -77.9% | +157.3% | 🟢 better cost efficiency |
| in=2048 out=256 | c1 → c4 | -70.8% | +252.4% | 🟢 better cost efficiency |
| in=2048 out=256 | c4 → c16 | -60.2% | +298.9% | 🟢 better cost efficiency |
| in=2048 out=256 | c16 → c64 | -13.2% | +669.0% | ⚪ similar |

## Caveats

- GPU hourly price `$3.70/hour` is a 2026-05-12 quoted reference; actual customer cost varies by provider, region, commitment.
- Cost is computed as `hourly_price / output_tok_per_s / 3600 * 1M` (output-token-based; total-token-based shown separately).
- Does not include amortized model loading, idle time, GPU underutilization between bursts.
- Synthetic benchmark; customer workload cost requires re-measurement.
