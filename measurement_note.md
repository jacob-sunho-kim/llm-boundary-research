# AXCOB H100 Measurement Note #1

**Production LLM Operating Boundaries on 1× H100 SXM5**
_Qwen 2.5 32B BF16 and Llama 3.1 70B FP8 — measured 2026-05-12 / Spheron Dedicated_

> _AXCOB BoundaryOS measures where production LLM serving stops scaling, validates whether the boundary is stable, classifies whether it is config-fixable, and generates executable operator policies for routing and admission control._

---

## 1. Executive Summary (3 numbers)

1. **Llama 3.1 70B FP8, ctx 8K, concurrency 4 → 16**: output throughput **+0.2%** (essentially flat at 86 tok/s), P99 TTFT **4,607 ms → 40,113 ms** (8.7× explosion). Adding concurrency past the boundary did not raise server throughput; it only increased user wait time.
2. **Repeatability** (n=3 trials): ctx 8K c4 / c16 boundary verdicts stable. P99 TTFT coefficient of variation ≤ 1.1%. The boundary is reproducible, not noise.
3. **Workload mix fairness**: with only 10% long-context traffic mixed into 90% short traffic on a shared vLLM pool, **short-request P99 TTFT degraded 4.3×** (360 ms → 1,532 ms). A small fraction of long requests degraded the majority short-request user experience.

---

## 2. What AXCOB Measures (BoundaryOS scope)

AXCOB BoundaryOS, applied to 1× H100 SXM5, produced:

- **Boundary Map** — model × context × concurrency → recommended / degraded / unfit / infeasible verdict
- **Cost Model** — cost per 1M output tokens by config, identifying "wasted concurrency" zones
- **Admission Control** — per-workload concurrency caps for interactive and async routes
- **Operator Policy v2** — executable if/then rules (with 15% safety margin + confidence + default route) for API gateway / vLLM router / scheduler
- **Prescription Map** — for the measured ctx 8K boundary, vLLM serving knobs (max_num_seqs, max_num_batched_tokens within safe range) did NOT move the boundary; queue split / model routing / hardware escalation is required
- **Repeatability Report** — n=3 re-measurement of critical boundary, COV ≤ 1.1%
- **Fairness Report** — short vs long user P99 under mixed workloads

---

## 3. Hardware and Methodology

| Item | Value |
|---|---|
| Provider | Spheron Dedicated (EU North 1) |
| GPU | NVIDIA H100 80GB HBM3 (SXM5) |
| Driver | 550.163.01 |
| CUDA toolkit | 12.4 system / cu126 torch backend |
| Engine | vLLM 0.19.1 (after fix from initial 0.20.2 CUDA 13 mismatch) |
| Attention | FlashAttention v3 |
| Models | `Qwen/Qwen2.5-32B-Instruct` (BF16); `RedHatAI/Meta-Llama-3.1-70B-Instruct-FP8` |
| KV cache dtype | BF16 (Qwen) / FP8 (Llama) |
| vLLM args (Llama) | `--max-num-seqs 64 --max-model-len 32768 --gpu-memory-utilization 0.95 --kv-cache-dtype fp8` |
| Workload | `vllm bench serve --dataset-name random` (synthetic) |
| Prefix cache | ON (vLLM default) |
| Telemetry | nvidia-smi 1 Hz CSV |
| Source label | `measured_by_axcob` |
| Total session cost | ≈ $6 (≈ 100 min Spheron Dedicated @ $3.70/hr) |

---

## 4. Findings

### Finding 1 — Single-stream illusion

- Llama 70B FP8 single-stream P99 TTFT = 162 ms. Production reaches 15,625 ms at concurrency 64 (same 1K context). Single-stream tests are not production tests.

### Finding 2 — Throughput ceiling at moderate concurrency

- ctx 8K c4: throughput 83 tok/s, P99 TTFT 4.6 s (🟡 degraded)
- ctx 8K c16: throughput 83 tok/s (+0.2%), P99 TTFT 40.1 s (🔴 unfit, 8.7×)
- Adding concurrency past the boundary did not raise server throughput; it only increased user wait time.

### Finding 3 — Safe zone differs by model

- Qwen 32B BF16: short context (128 in) interactive up to c64; long context (2K in) interactive up to c4.
- Llama 70B FP8: 1K context interactive up to c4; 8K context interactive only at c1; 28K context degraded even at c1.
- Operating boundary is model-dependent and must be measured per model, not assumed by parameter count.

### Finding 4 — Config sweep did not move the boundary

- 6 vLLM serving configurations tested (`max_num_seqs ∈ {16, 64, 256}`, `max_num_batched_tokens ∈ {2048, 8192, 16384}`, `chunked_prefill on/off`).
- 9/9 successful (config × concurrency) cells showed `no_change` vs baseline (P99 TTFT delta < 5%).
- 2 configurations (`max_num_batched_tokens=16384`, `--no-enable-chunked-prefill`) failed at startup with KV cache OOM — classified as unsafe configs.
- This ctx 8K boundary is **not config-fixable** under the measured setup. Prescription: queue split, model routing, async route, or hardware escalation.

### Finding 5 — Boundary is repeatable

- ctx 8K c4 (3 trials): P99 TTFT 4,562–4,653 ms (mean 4,594 ms, COV 1.1%) — verdict degraded stable
- ctx 8K c16 (3 trials): P99 TTFT 40,065–40,105 ms (mean 40,083 ms, COV 0.0%) — verdict unfit stable
- The boundary verdict is not noise; under the measured environment, it is reliably reproducible.

### Finding 6 — Mixed workload fairness breakdown

- Baseline 100% short, c15: short P99 TTFT = 360 ms
- 90% short + 10% long parallel mix (c15 + c5 on shared vLLM): **short P99 TTFT = 1,532 ms** (4.3× degradation)
- Long-request P99 in mix increased only 1.1× from its alone-baseline
- 50% short + 50% long mix produced short P99 = 594 ms (1.7× degradation) — interestingly less than 90/10. Scheduler behavior is sensitive to request arrival pattern and batching shape; treat as evidence of interference risk, not a monotonic traffic-ratio law.

### Additional Finding — Marketing vs measured context limit

- Llama 3.1 advertised context: **128K**.
- Measured maximum interactive context on 1× H100 SXM5 with FP8 weights + FP8 KV cache: **~28K is degraded even at c1; 32K is borderline**.
- The gap between advertised and operationally-feasible context on single-GPU is ~4×.

---

## 5. Operator Policy (v2 with safety margin + confidence + default)

### Llama 3.1 70B FP8 / 1× H100 SXM5 policy

| Rule (input_tokens_lte, with 15% safety margin) | Confidence | Route | Interactive cap | Async cap |
|---|---|---|---:|---:|
| ≤ 869 | high | interactive | 4 | 16 |
| ≤ 6,962 | medium | interactive_low_qps | 1 | 4 |
| ≤ 24,370 | high | async_only | — | 1 |
| (else) | default | reject_or_manual_review | — | — |

### Qwen 2.5 32B BF16 / 1× H100 SXM5 policy

| Rule | Confidence | Route | Interactive cap |
|---|---|---|---:|
| ≤ 108 | high | interactive | 64 |
| ≤ 1,740 | medium | interactive | 4 |
| (else) | default | reject_or_manual_review | — |

### Cross-model fairness rule (from Round 3.2)

- Mixed short + long traffic on the same vLLM pool produced **4.3× short-user P99 degradation** at 10% long mix.
- **Required**: short ≤ 1K and long > 1K must be routed to separate vLLM pools, not the same `max_num_seqs` queue.

Full policy JSON: `measured_runs/h100_round2_llama70b_20260512/operator_policy.json` and `h100_round1_qwen32b_20260512/operator_policy.json`.

---

## 6. Caveats (mandatory for external review)

- All measurements are **synthetic benchmark** (`vllm bench serve --dataset-name random`). Customer workloads (RAG, code, agent, multi-turn) require re-measurement.
- Results apply to **1× H100 SXM5 under this specific vLLM 0.19.1 config**. Different provider, version, GPU class, or quantization may produce different boundaries.
- vLLM's **prefix caching is enabled (default)** in this run. Workloads with low prefix reuse may show different TTFT.
- **Repeatability covers only the 2 critical boundary configs** (ctx 8K c4/c16), not the full sweep. Cross-provider and customer-workload repeatability remains future work.
- **Root cause analysis is candidate-level only** (prefill-dominated collapse, scheduler saturation, memory pressure candidates). Precise attribution requires DCGM / Nsight profiling — not in this measurement.
- Per-class fairness result (Round 3.2) was n=200 short + n=20 long per scenario. Larger n would tighten confidence intervals.
- Policy thresholds in section 5 include **15% safety margin** on measured input_tokens (Llama 70B 8191 → policy threshold 6962). This is conservative; production prompts vary.

---

## 7. Future research directions

This first measurement is limited to one platform / one engine / one workload class. Open questions for follow-up investigation:

1. **Cross-provider repeatability** — same Llama 70B FP8 + same configs on Lambda H100 / RunPod / other NeoCloud. Does the boundary reproduce, or is it Spheron-specific?
2. **vLLM version sensitivity** — repeat on vLLM 0.20.x / 0.21.x to see if scheduler changes move the boundary.
3. **Customer-workload replay** — replace `--dataset-name random` with replayed customer prompt distribution (RAG, chat, agent, code). Does the c4→c16 throughput-ceiling pattern persist?
4. **DCGM / Nsight attribution** — separate prefill-dominated collapse from scheduler saturation from memory pressure as root cause candidates.
5. **Larger hardware** — H200 (141 GB HBM3e) and B200 (192 GB HBM3e) measurements to test whether the boundary is HBM-capacity-limited or scheduler-limited.
6. **Cross-day repeatability** — re-measure ctx 8K c4 / c16 7 days later, different instance, see if COV ≤ 1.1% holds.
7. **Prefix-caching off** — measure boundary with vLLM prefix caching disabled to separate prefix-cache benefits from scheduler behavior.
8. **Operator policy dry-run** — apply the generated policy JSON to a real production log replay and measure routing decision distribution.

---

**Contact** (for measurement review / criticism / replication discussion): via LinkedIn DM to the author, or open an issue in this repository.
**Source label**: `measured_by_axcob` (data provenance tag preserved across rounds)
**Reproducibility**: all per-round `*.json`, `run.log`, `*_bench.log`, `gpu_telemetry_*.csv`, `pip_freeze.txt`, `nvidia_smi_full.txt`, `uname.txt`, and analysis script versions retained in this repository.
