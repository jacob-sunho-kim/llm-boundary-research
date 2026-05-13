# Boundary Insights

> _Single-stream tests are not production tests. This measurement framework finds the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

Corpus: `round3_2_workload_mix`

## Verdict tally (6 configs)

- 🟢 recommended: **5**
- 🟡 unsafe: **0**
- 🔴 infeasible: **0**

## Concurrency collapse per workload

### input=127 output=64

- Concurrency c10 → c15: P99 TTFT **2.6×** (594ms → 1532ms)
- Throughput **1.7×** (205.5 → 341.0 tok/s); ideal 2×, actual scaling efficiency **110.6%**

### input=2047 output=256

- Concurrency c5 → c10: P99 TTFT **1.9×** (1688ms → 3202ms)
- Throughput **1.5×** (147.6 → 226.9 tok/s); ideal 2×, actual scaling efficiency **76.9%**

## Throughput-ceiling boundaries (auto-detected)

Adding concurrency past these points increases latency without raising server throughput. **Cap concurrency at the lower side**:

- **input=127 output=64** c15→c15: throughput -22.3%, P99 TTFT 4.3× — _Do not increase concurrency beyond 15 for input=127 output=64 on this hardware. Going to concurrency=15 keeps throughput flat (-22.3%) while P99 TTFT explodes 4.3x (360ms -> 1532ms)._

