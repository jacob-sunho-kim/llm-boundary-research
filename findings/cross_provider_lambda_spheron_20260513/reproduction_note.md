# Cross-Provider Reproduction — Llama 3.1 70B FP8 on Spheron and Lambda H100 SXM5

_Personal research replication of the 2026-05-12 Spheron H100 boundary measurement, rerun on Lambda Cloud on 2026-05-13. Same vLLM 0.19.1, same model, same `vllm bench serve --dataset-name random` protocol, instance-local bench client on both providers._

## TL;DR

The critical ctx 8K cells reproduced almost exactly across providers under fresh-server conditions.

| | Spheron baseline | Lambda Round 3.5 (n=3 trials mean, fresh restart) | Ratio |
|---|---|---|---|
| ctx 8K c=4 P99 / throughput | 4,607 ms / 83.0 tok/s | 4,637 ms / 85.4 tok/s | **1.007× P99, 1.029× thr** |
| ctx 8K c=16 P99 / throughput | 40,113 ms / 83.2 tok/s | 40,280 ms / 85.8 tok/s | **1.004× P99, 1.031× thr** |

The ctx 28K long-context series (c=1/c=4/c=16/c=32) also matched within 0.95-1.00× P99 in the Round 2 sweep. The original Lambda Round 2 ctx 8K cells looked worse than Spheron (2.51× P99 at c=4) but the gap closed when the vLLM server was restarted. We classify the warm-vs-fresh delta as a separate observation (see `server_state_drift_note.md`).

The conclusion is: **the structural serving boundary reproduced across two H100 SXM5 providers under matched protocol and fresh-server conditions.**

---

## 1. Protocol identity

| Item | Value |
|---|---|
| GPU | 1× NVIDIA H100 SXM5 80 GB HBM3 (both providers) |
| Engine | vLLM 0.19.1 + FlashAttention v3 |
| Model | `RedHatAI/Meta-Llama-3.1-70B-Instruct-FP8` |
| KV cache dtype | FP8 |
| vLLM args | `--max-num-seqs 64 --max-model-len 32768 --gpu-memory-utilization 0.95 --kv-cache-dtype fp8` |
| Workload | `vllm bench serve --dataset-name random` |
| Prefix cache | ON (vLLM default) |
| Bench client location | **instance-local localhost on both providers** |

### Differences (intentionally uncontrolled, recorded for honesty)

| Item | Spheron | Lambda |
|---|---|---|
| Region | EU North 1 | Lambda-assigned, on_demand |
| Driver | 550.163.01 | 580.105.08 |
| CUDA toolkit (driver level) | 12.4 | 13.0 |
| Torch wheel | cu126 | cu126 |
| On-demand price | $3.70 / hr | $4.29 / hr |

The two stacks are not byte-identical. A real cross-provider replication must accept that. Protocol identity is at the vLLM + model + workload + bench-client-location layer.

---

## 2. Full per-cell comparison (Round 2 + Round 3.5)

The 11-cell protocol: ctx 1K (c=1, 4, 16, 64) + ctx 8K (c=1, 4, 16) + ctx 28K (c=1, 4, 16, 32). Round 2 ran the full sweep on a long-uptime Lambda vLLM server. Round 3.5 reran the critical ctx 8K pair on a freshly restarted vLLM server.

See [`lambda_vs_spheron_summary.csv`](./lambda_vs_spheron_summary.csv) for the machine-readable form.

| Cell | Spheron P99 | Lambda Round 2 P99 (warm) | Lambda Round 3.5 P99 (fresh, n=3 mean) | Ratio used in TL;DR |
|---|---:|---:|---:|---:|
| ctx 1K c=1 | 161 ms | 375 ms | _not rerun in 3.5_ | 2.32× (short-context single-stream outlier; does not persist at longer-context c=1) |
| ctx 1K c=4 | 622 ms | 611 ms | _not rerun_ | 0.98× |
| ctx 1K c=16 | 5,457 ms | 4,946 ms | _not rerun_ | 0.91× |
| ctx 1K c=64 | 15,625 ms | 15,420 ms | _not rerun_ | 0.99× |
| ctx 8K c=1 | 1,169 ms | 1,159 ms | _not rerun_ | 0.99× |
| **ctx 8K c=4** | **4,607 ms** | **11,565 ms** (warm) | **4,637 ms** (fresh mean) | **1.007× (fresh vs Spheron)** |
| **ctx 8K c=16** | **40,113 ms** | **54,382 ms** (warm) | **40,280 ms** (fresh mean) | **1.004× (fresh vs Spheron)** |
| ctx 28K c=1 | 5,361 ms | 5,290 ms | _not rerun_ | 0.99× |
| ctx 28K c=4 | 42,752 ms | 42,761 ms | _not rerun_ | **0.9998×** |
| ctx 28K c=16 (OOM-probe band) | 116,573 ms | 116,739 ms | _not rerun_ | 1.001× |
| ctx 28K c=32 (OOM-probe band) | 116,485 ms | 111,643 ms | _not rerun_ | 0.96× |

---

## 3. What this says

- The 2026-05-12 Spheron ctx 8K c=4→c=16 throughput plateau + P99 explosion **is not a single-provider artifact**. It reproduced on Lambda under fresh-server conditions.
- The ctx 28K long-context series matched almost exactly across providers, including the c=4 cell at 0.9998× P99.
- The Round 2 Lambda warm-server ctx 8K degradation (which initially looked like provider-sensitive severity) **closed after a fresh vLLM restart**. Mechanism for the warm vs fresh delta is not attributed — see `server_state_drift_note.md`.

## 4. What this does not say

- Not universal across all H100 deployments.
- Not provider-agnostic across all cloud vendors.
- Not hardware-agnostic outside H100 SXM5 80 GB HBM3.
- Not vLLM-version-agnostic outside 0.19.1.
- Not workload-agnostic outside `dataset-name random`.
- The ctx 1K c=1 single-stream gap (2.32×) is unexplained. It did not persist at ctx 8K c=1 or ctx 28K c=1.

## 5. Caveats (mandatory)

1. Two providers only: Spheron Dedicated and Lambda Cloud on_demand. No claim about NCP, KT Cloud, AWS p5, CoreWeave, Together AI, RunPod, etc.
2. Same chip class only (H100 SXM5 80 GB HBM3). PCIe variants, H200, B200, MI300 not measured.
3. Same engine version on both. Scheduler differences across 0.18 / 0.20 / 0.21 not tested.
4. Same workload class (synthetic random prompts). Real RAG / chat / agent shapes not measured.
5. Driver / CUDA differed (Spheron 550.163 / 12.4 vs Lambda 580.105 / 13.0). The cross-provider reproduction therefore tolerates that level of stack drift; it does not prove behavior at any specific newer / older driver.
6. Root-cause attribution remains candidate-level. We have not isolated prefill saturation vs scheduler queue blowup vs memory-bandwidth pressure as the dominant mechanism. DCGM / Nsight profiling is future work.
7. Per-cell sample size: ctx 1K n=50, ctx 8K n=30, ctx 28K n=20. Round 3.5 critical pair n=3 trials of n=20 each.

## 6. Raw artifacts

Every cell has a raw JSON, run log, environment metadata, and (for the full Round 2) GPU 1 Hz telemetry. See subdirectories of this folder:

- `round2_llama70b_lambda/` — 11 raw bench JSONs from the Round 2 boundary sweep
- `round3_5_repeatability_lambda/` — 6 raw bench JSONs (c=4 × 3 trials + c=16 × 3 trials) under fresh server
- `round3_2_mix_lambda/` and `round3_2_n100_lambda/` — fairness scenarios (see `fairness_replay_note.md`)
- `round3_1_configsweep_lambda/` — added once Round 3.1 completes
- `lambda_vs_spheron_summary.csv` — per-cell numeric form

Spheron raw bundle for the 2026-05-12 baseline: see `measurement_note.md` in the repo root and `findings/round2_llama70b_fp8/`.

---

_Source label: `measured_by_axcob` (data provenance tag, not company branding). Sprint duration: ~110 min on Lambda. Sprint cost: ~$8._
