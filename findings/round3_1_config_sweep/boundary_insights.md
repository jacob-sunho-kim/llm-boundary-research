# Boundary Insights

> _Single-stream tests are not production tests. This measurement framework finds the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

Corpus: `round3_1_config_sweep`

## Verdict tally (12 configs)

- 🟢 recommended: **0**
- 🟡 unsafe: **0**
- 🔴 infeasible: **0**

## Concurrency collapse per workload

### input=8191 output=256

- Concurrency c4 → c32: P99 TTFT **11.5×** (4648ms → 53570ms)
- Throughput **1.0×** (86.2 → 82.9 tok/s); ideal 8×, actual scaling efficiency **12.0%**

