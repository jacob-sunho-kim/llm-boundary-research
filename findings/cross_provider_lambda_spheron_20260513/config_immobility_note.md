# Config-Sweep Reproduction Note — ctx 8K Boundary Immobility on Spheron and Lambda

_Personal research follow-up. Primary cross-provider finding is in `reproduction_note.md`. This note documents the third major sprint observation: across two H100 SXM5 providers, the ctx 8K boundary did not move under the tested vLLM serving-side config changes._

## TL;DR

**Across 6 vLLM serving configs on Lambda H100 SXM5, ctx 8K c=4 / c=16 / c=32 P99 TTFT cells stayed within ±1.1 % of each other** — and within ~1.00× of the Spheron baseline. Spheron's Round 3.1 had already reported 9/9 config-cells as `no_change`. Lambda's 18/18 cells reproduce that finding under a different code path and a newer driver / CUDA stack.

The boundary is immobile within the tested knobs. The intervention path is somewhere else (admission control, queue separation, model routing, larger / multi-GPU, or a different serving architecture) — not vLLM serving-side knob tuning.

## Lambda Round 3.1 results (18 cells, 6 configs)

| Config | c=4 P99 | c=16 P99 | c=32 P99 | Throughput | Startup |
|---|---:|---:|---:|---:|---|
| baseline | 4,532 ms | 40,000 ms | 51,809 ms | 86.4-86.5 tok/s | ✓ |
| seqs16 (max_num_seqs=16) | 4,565 ms | 40,000 ms | 51,792 ms | 86.3-86.5 tok/s | ✓ |
| seqs256 (max_num_seqs=256) | 4,573 ms | 40,018 ms | 51,832 ms | 86.3-86.5 tok/s | ✓ |
| tokens2048 (max_num_batched_tokens=2048) | 4,527 ms | 39,989 ms | 51,812 ms | 86.3-86.5 tok/s | ✓ |
| tokens16384 (max_num_batched_tokens=16384) | 4,575 ms | 39,989 ms | 51,823 ms | 86.3-86.5 tok/s | ✓ |
| no_chunked_prefill (chunked_prefill=off) | 4,554 ms | 40,010 ms | 51,808 ms | 86.4-86.5 tok/s | ✓ |
| **Range (max / min)** | **1.011×** | **1.001×** | **1.001×** | **1.002×** | — |

0 OOM events. 0 startup failures.

Numeric CSV: [`lambda_config_sweep_results.csv`](./lambda_config_sweep_results.csv).

## Cross-provider comparison

| Provider | Configs tested | Cells "no_change" | Startup OOM | Boundary moved by any tested knob? |
|---|---|---|---|---|
| Spheron (2026-05-12 Round 3.1) | 6 configs | **9/9** | 2 (max_num_batched_tokens=16384, no chunked_prefill) | **No** |
| Lambda (2026-05-13 Round 3.1) | 6 configs | **18/18** | 0 | **No** |

Lambda safely launched the two configs that crashed at startup on Spheron (`max_num_batched_tokens=16384`, `chunked_prefill=off`). Mechanism for the Spheron startup OOM vs Lambda success delta is **not attributed** — possibly driver/CUDA version difference, possibly memory allocator behavior. Lambda's wider successful coverage **strengthens** the immobility finding because it expands the set of safe-to-launch configs that still failed to move the boundary.

## Precise framing

✅ Within the tested vLLM serving-side knobs (`max_num_seqs ∈ {16, 64, 256}`, `max_num_batched_tokens ∈ {2048, 8192, 16384}`, `chunked_prefill ∈ {on, off}`), the ctx 8K boundary did not move on either provider.

❌ The ctx 8K boundary is impossible to move.
❌ vLLM config does not matter.
❌ Config tuning cannot solve this.

What was **not tested**:

- Engine alternatives (SGLang, TensorRT-LLM)
- Multi-GPU (tensor parallel, pipeline parallel)
- Disaggregated prefill (NVIDIA Dynamo, LMCache MP)
- Speculative decoding (Medusa, EAGLE)
- Prefix cache disabled
- Different vLLM versions (only 0.19.1 tested)
- KV cache offload to host DRAM
- Quantization variations (FP8 KV only; no BF16 KV / INT8 / etc. tested)

The "config-immobile" claim is bounded by the tested knob set above.

## What this implies

The ctx 8K c=4→c=16 throughput plateau + P99 explosion **does not appear to be tunable within standard vLLM serving args** under this protocol on either provider. Possible intervention paths sit at other layers:

- **Admission control** — at the gateway / scheduler layer, classify request length and route short vs long to separate pools or queues.
- **Queue separation** — physical separation of short-request and long-request vLLM instances.
- **Model routing** — a smaller / faster model for high-concurrency interactive traffic; the 70B model only for low-concurrency or async batch.
- **Hardware escalation** — multi-GPU, disaggregated serving (prefill / decode separated), or larger-memory hardware.
- **Different serving architecture** — non-vLLM stacks (SGLang, TensorRT-LLM), or vLLM with NVIDIA Dynamo / LMCache MP / Mooncake disaggregation.

None of these are claimed as solutions. They are the candidate intervention surfaces that would need to be tested next.

## Caveats

1. Two providers only. Same H100 SXM5 chip class.
2. Same vLLM version (0.19.1) on both.
3. Same workload class (synthetic random prompts).
4. Same model (Llama 3.1 70B FP8).
5. 6 config combinations tested. Many more vLLM args exist; the boundary may move under different combinations not tested here.
6. The Spheron 2 OOM startups (max_num_batched_tokens=16384, no chunked_prefill) succeeded on Lambda. The startup difference is not attributed to a mechanism.

## Raw artifacts

- `round3_1_configsweep_lambda/` — 18 raw JSON bench results + 18 bench logs + run.log
- `lambda_config_sweep_results.csv` — per-config / per-concurrency numeric form

---

_Source label: `measured_by_axcob`. Lambda Round 3.1 sprint: 2026-05-13 07:08-07:32 UTC, ~24 minutes._
