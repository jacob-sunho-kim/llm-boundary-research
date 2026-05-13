# Boundary Insights

> _Single-stream tests are not production tests. This measurement framework finds the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

Corpus: `round2_llama70b_fp8`

## Verdict tally (11 configs)

- 🟢 recommended: **3**
- 🟡 unsafe: **0**
- 🔴 infeasible: **2**

## Single-stream illusion

At concurrency 1, **2/3** configs look healthy. This is the production trap: single-stream tests give false confidence.

- `ctx1k_c1` (input=1023, output=256): P99 TTFT 162ms, throughput 37.1 tok/s — verdict: **recommended**
- `ctx8k_c1` (input=8191, output=256): P99 TTFT 1170ms, throughput 31.8 tok/s — verdict: **recommended**
- `ctx28k_c1` (input=28671, output=256): P99 TTFT 5362ms, throughput 20.4 tok/s — verdict: **degraded**

## Concurrency collapse per workload

### input=1023 output=256

- Concurrency c1 → c64: P99 TTFT **96.6×** (162ms → 15625ms)
- Throughput **14.6×** (37.1 → 541.9 tok/s); ideal 64×, actual scaling efficiency **22.8%**

### input=8191 output=256

- Concurrency c1 → c16: P99 TTFT **34.3×** (1170ms → 40113ms)
- Throughput **2.6×** (31.8 → 83.2 tok/s); ideal 16×, actual scaling efficiency **16.4%**

### input=28671 output=256

- Concurrency c1 → c32: P99 TTFT **21.7×** (5362ms → 116485ms)
- Throughput **1.0×** (20.4 → 20.5 tok/s); ideal 32×, actual scaling efficiency **3.1%**

## Throughput-ceiling boundaries (auto-detected)

Adding concurrency past these points increases latency without raising server throughput. **Cap concurrency at the lower side**:

- **input=8191 output=256** c4→c16: throughput +0.2%, P99 TTFT 8.7× — _Do not increase concurrency beyond 4 for input=8191 output=256 on this hardware. Going to concurrency=16 keeps throughput flat (+0.2%) while P99 TTFT explodes 8.7x (4607ms -> 40113ms)._
- **input=28671 output=256** c1→c4: throughput +0.5%, P99 TTFT 8.0× — _Do not increase concurrency beyond 1 for input=28671 output=256 on this hardware. Going to concurrency=4 keeps throughput flat (+0.5%) while P99 TTFT explodes 8.0x (5362ms -> 42752ms)._
- **input=28671 output=256** c4→c16: throughput +0.0%, P99 TTFT 2.7× — _Do not increase concurrency beyond 4 for input=28671 output=256 on this hardware. Going to concurrency=16 keeps throughput flat (+0.0%) while P99 TTFT explodes 2.7x (42752ms -> 116573ms)._

## Recommended actions for infeasible configs

- `hard_failure_or_timeout_observed`
- `cap_concurrency_strictly`
- `separate_long_context_queue`
- `evaluate_multi_gpu_or_larger_memory_gpu`
- `evaluate_smaller_model_routing`
- `add_admission_control_with_timeout`

