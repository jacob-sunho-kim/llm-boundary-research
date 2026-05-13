# AXCOB Boundary Insights

> _Single-stream tests are not production tests. AXCOB measures the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

Corpus: `h100_round1_qwen32b_20260512`

## Verdict tally (8 configs)

- 🟢 recommended: **6**
- 🟡 unsafe: **1**
- 🔴 infeasible: **1**

## Single-stream illusion

At concurrency 1, **2/2** configs look healthy. This is the production trap: single-stream tests give false confidence.

- `short_c1` (input=128, output=64): P99 TTFT 41ms, throughput 41.2 tok/s — verdict: **recommended**
- `long_c1` (input=2048, output=256): P99 TTFT 231ms, throughput 40.2 tok/s — verdict: **recommended**

## Concurrency collapse per workload

### input=128 output=64

- Concurrency c1 → c64: P99 TTFT **5.6×** (41ms → 229ms)
- Throughput **42.0×** (41.2 → 1731.7 tok/s); ideal 64×, actual scaling efficiency **65.7%**

### input=2048 output=256

- Concurrency c1 → c64: P99 TTFT **108.1×** (231ms → 24971ms)
- Throughput **9.9×** (40.2 → 399.1 tok/s); ideal 64×, actual scaling efficiency **15.5%**

## Recommended actions for infeasible configs

- `cap_concurrency_below_boundary`
- `separate_long_context_queue`
- `test_chunked_prefill`
- `evaluate_multi_gpu_or_larger_memory_gpu`
- `evaluate_smaller_model_routing`

