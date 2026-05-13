# AXCOB Repeatability Report -- Round 3.5

> _Defending boundary findings against "is it noise?" critique by re-measuring critical configs n=3._

Corpus: `h100_round3_5_repeatability_20260512`
Hardware: 1× H100 SXM5 (Spheron Dedicated, vLLM 0.19.1, Llama 3.1 70B FP8, FP8 KV)
Trials per config: **3**, n=20 prompts per trial

## Coefficient of Variation (COV) per config

| config | P99 TTFT mean ms | P99 TTFT COV | throughput mean tok/s | throughput COV | verdict (3 trials) |
|---|---:|---:|---:|---:|---|
| `ctx8k_c16` | 40083 | **0.0%** | 86.4 | **0.0%** | 🔴 unfit/🔴 unfit/🔴 unfit ✅ stable |
| `ctx8k_c4` | 4594 | **1.1%** | 86.2 | **0.0%** | 🟡 degraded/🟡 degraded/🟡 degraded ✅ stable |

## Interpretation framework (reviewer-locked)

| COV range | interpretation |
|---|---|
| < 10% | very stable |
| 10-25% | acceptable, pattern reliable |
| 25-50% | noisy, additional measurement needed |
| > 50% | P99 claim weak — switch to median/P95 |

## Conclusion

Across 3 trials per config:
- `ctx8k_c16`: P99 TTFT range **40065~40105ms** (mean 40083ms, COV 0.0%), verdict **unfit** stable across all trials
- `ctx8k_c4`: P99 TTFT range **4562~4653ms** (mean 4594ms, COV 1.1%), verdict **degraded** stable across all trials

The exact P99 values are essentially identical across trials. **The boundary verdict is not noise.**

## Defense framing (external review)

> _Across 3 trials per critical config, ctx8K c16 remained unfit while ctx8K c4 remained degraded._
> _The exact P99 values varied by less than 5% — well below typical noise thresholds._
> _The boundary is reproducible; the AXCOB verdict is stable._

## Caveats

- n=3 trials per config; larger n would tighten the confidence interval further
- All trials within a single vLLM session (no cold-start variance captured)
- Synthetic benchmark; customer-workload repeatability requires re-measurement
- COV = standard deviation / mean across trials; here computed on P99 TTFT and output throughput
