# AXCOB Boundary Insights

> _Single-stream tests are not production tests. AXCOB measures the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

Corpus: `h100_round3_configsweep_20260512`

## Verdict tally (12 configs)

- 🟢 recommended: **0**
- 🟡 unsafe: **0**
- 🔴 infeasible: **0**

## Concurrency collapse per workload

### input=8191 output=256

- Concurrency c4 → c32: P99 TTFT **11.5×** (4648ms → 53570ms)
- Throughput **1.0×** (86.2 → 82.9 tok/s); ideal 8×, actual scaling efficiency **12.0%**

