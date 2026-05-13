# Boundary Insights

> _Single-stream tests are not production tests. This measurement framework finds the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

Corpus: `round3_5_repeatability`

## Verdict tally (6 configs)

- 🟢 recommended: **0**
- 🟡 unsafe: **0**
- 🔴 infeasible: **0**

## Concurrency collapse per workload

### input=8191 output=256

- Concurrency c4 → c16: P99 TTFT **8.6×** (4654ms → 40105ms)
- Throughput **1.0×** (86.2 → 86.3 tok/s); ideal 4×, actual scaling efficiency **25.0%**

## Throughput-ceiling boundaries (auto-detected)

Adding concurrency past these points increases latency without raising server throughput. **Cap concurrency at the lower side**:

- **input=8191 output=256** c4→c16: throughput +0.2%, P99 TTFT 8.8× — _Do not increase concurrency beyond 4 for input=8191 output=256 on this hardware. Going to concurrency=16 keeps throughput flat (+0.2%) while P99 TTFT explodes 8.8x (4562ms -> 40066ms)._

