# LLM Production Boundary Measurements

A personal research repository investigating where production LLM serving stops scaling — measured directly on rented GPU, not extrapolated from vendor blog posts.

> **Single-stream tests are not production tests.** This repo documents reproducible operating boundaries (throughput ceilings, fairness breakdowns, repeatability) observed under controlled measurement.

---

## What's in this repo

| Path | Content |
|---|---|
| [`measurement_note.md`](./measurement_note.md) | First measurement report — 1× H100 SXM5, Llama 3.1 70B FP8, 5 rounds, 7-section format |
| [`findings/`](./findings/) | Raw per-round corpus: bench JSONs, per-run logs, GPU telemetry CSV (1 Hz × 110 min), environment metadata, session logs |
| [`scripts/`](./scripts/) | The 8-generator analysis pipeline + bench orchestrators that produced everything in `findings/` |
| [`security_check.md`](./security_check.md) | Token / instance cleanup checklist (transparency record) |

## First measurement — TL;DR

**Setup**: 1× NVIDIA H100 SXM5 80 GB (Spheron Dedicated, EU North 1, ~100 min, ~$7), vLLM 0.19.1 + FlashAttention v3, Llama 3.1 70B FP8 with FP8 KV cache, `vllm bench serve --dataset-name random`, prefix caching ON.

**Three findings worth a second look:**

1. **Throughput ceiling at ctx 8K c4 → c16** — output throughput increased **+0.2%** (83.05 → 83.20 tok/s) while P99 TTFT exploded **8.7×** (4,607 ms → 40,113 ms). Adding concurrency past the boundary did not raise server throughput; it only increased user wait time.

2. **Repeatability** — re-measured ctx 8K c4 and c16 three times each in the same vLLM session. P99 TTFT coefficient of variation **≤ 1.1%**. The boundary is reproducible, not session noise.

3. **Workload mix fairness** — 10% long-context traffic mixed into 90% short traffic on a shared vLLM pool degraded short-request P99 TTFT **4.3×** (360 ms → 1,532 ms).

Plus one negative finding I think matters: a 6-config × 3-concurrency vLLM serving-knob sweep (`max_num_seqs`, `max_num_batched_tokens`, `enable_chunked_prefill`) produced **9/9 cells within ±5% of baseline** at ctx 8K. Within this measurement scope, vLLM serving knobs did not move this boundary.

See [`measurement_note.md`](./measurement_note.md) for the full report, methodology, caveats, and per-rule operator-policy JSON.

---

## Why this exists

I am a working engineer (current employer separate from this side investigation). On weekends I have been curious about a specific question: **where exactly does production LLM serving stop scaling on a single GPU, and is that boundary reproducible enough to inform routing policy?**

This repository is the first artifact of that investigation. Subsequent measurements will land here as additional `findings/round_N_*/` folders.

If you find a methodology error, a mis-tuned vLLM config, an over-interpreted number, or a missing caveat — **please open an issue.** External pushback is more valuable than internal validation.

## Caveats (please read)

- **Synthetic workload** (`vllm bench serve --dataset-name random`). Real RAG / code / agent / chat workloads will differ.
- **One platform** (Spheron Dedicated), **one GPU class** (H100 SXM5), **one vLLM version** (0.19.1). Not validated on H200 / B200 / multi-GPU / other providers.
- **Prefix caching is ON** (vLLM default). Workloads with low prefix reuse may show different TTFT.
- **Repeatability covers only the 2 critical boundary configs** (ctx 8K c4 / c16), not the full sweep. Cross-provider and cross-day repeatability is future work.
- **Root cause is candidate-level only** (prefill-dominated collapse, scheduler saturation, memory pressure). Precise attribution requires DCGM / Nsight profiling, which is not in this measurement.
- **Fairness result** uses n=200 short + n=20 long per scenario. Larger n would tighten the 4.3× confidence interval.

## Reproducing

Each round folder contains a `run.log` with the exact `vllm bench serve` invocation. The `scripts/run_round*.sh` files are the orchestrators used. Hardware and software versions are pinned in [`findings/environment/`](./findings/environment/) (`pip_freeze.txt`, `nvidia_smi_full.txt`, `uname.txt`).

If you replicate the c4 → c16 throughput-flat / P99-explosion pattern on different hardware or a different vLLM version — I would very much like to know.

## License

Code: MIT. Findings (measurement data, reports): CC-BY-4.0.

## Contact

Open an issue, or LinkedIn DM the repo owner (search "Jacob Sunho Kim"). I treat methodology criticism as the highest-priority signal.
