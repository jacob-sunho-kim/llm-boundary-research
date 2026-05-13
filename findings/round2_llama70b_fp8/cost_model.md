# AXCOB Cost Model -- h100_round2_llama70b_20260512

> _Cost per token is the same at the throughput ceiling, but UX collapses. Adding concurrency past the boundary wastes money on bad UX without economic gain._

Hardware: `spheron_h100_sxm5_dedicated` @ **$3.70/hour**

## Cost per 1M tokens by config

| label | input | output | conc | out tok/s | $ / 1M out tokens | $ / 1M total tokens | P99 TTFT ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| ctx1k_c1 | 1023 | 256 | 1 | 37.1 | $27.717 | $5.548 | 162 |
| ctx1k_c4 | 1023 | 256 | 4 | 131.5 | $7.816 | $1.565 | 623 |
| ctx1k_c16 | 1023 | 256 | 16 | 321.4 | $3.198 | $0.640 | 5458 |
| ctx1k_c64 | 1023 | 256 | 64 | 541.9 | $1.897 | $0.380 | 15625 |
| ctx8k_c1 | 8191 | 256 | 1 | 31.8 | $32.319 | $0.979 | 1170 |
| ctx8k_c4 | 8191 | 256 | 4 | 83.0 | $12.376 | $0.375 | 4607 |
| ctx8k_c16 | 8191 | 256 | 16 | 83.2 | $12.353 | $0.374 | 40113 |
| ctx28k_c1 | 28671 | 256 | 1 | 20.4 | $50.394 | $0.446 | 5362 |
| ctx28k_c4 | 28671 | 256 | 4 | 20.5 | $50.127 | $0.444 | 42752 |
| ctx28k_oom_c16 | 28671 | 256 | 16 | 20.5 | $50.151 | $0.444 | 116573 |
| ctx28k_oom_c32 | 28671 | 256 | 32 | 20.5 | $50.116 | $0.444 | 116485 |

## Throughput-ceiling cost analysis

Adjacent concurrency levels with same throughput but higher latency = wasted concurrency cost.

| workload | from c → to c | cost/token change | P99 TTFT change | verdict |
|---|---|---:|---:|---|
| in=1023 out=256 | c1 → c4 | -71.8% | +284.6% | 🟢 better cost efficiency |
| in=1023 out=256 | c4 → c16 | -59.1% | +776.1% | 🟢 better cost efficiency |
| in=1023 out=256 | c16 → c64 | -40.7% | +186.3% | 🟢 better cost efficiency |
| in=8191 out=256 | c1 → c4 | -61.7% | +293.8% | 🟢 better cost efficiency |
| in=8191 out=256 | c4 → c16 | -0.2% | +770.7% | 🔴 wasted concurrency (no cost gain, bad UX) |
| in=28671 out=256 | c1 → c4 | -0.5% | +697.3% | 🔴 wasted concurrency (no cost gain, bad UX) |
| in=28671 out=256 | c4 → c16 | +0.0% | +172.7% | 🔴 wasted concurrency (no cost gain, bad UX) |
| in=28671 out=256 | c16 → c32 | -0.1% | -0.1% | ⚪ similar |

## Caveats

- GPU hourly price `$3.70/hour` is a 2026-05-12 quoted reference; actual customer cost varies by provider, region, commitment.
- Cost is computed as `hourly_price / output_tok_per_s / 3600 * 1M` (output-token-based; total-token-based shown separately).
- Does not include amortized model loading, idle time, GPU underutilization between bursts.
- Synthetic benchmark; customer workload cost requires re-measurement.
