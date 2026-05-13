# AXCOB Prescription Map -- Round 3.1 Config Sweep

> _AXCOB measures where production LLM serving stops being safe, and tells operators what to do next._

Corpus: `h100_round3_configsweep_20260512`
Baseline config: `baseline`
Workload: input 8192 + output 256 (ctx8k) on 1×H100 SXM5, Llama 3.1 70B FP8

## Concurrency c4

| config | P99 TTFT ms | P99 delta | throughput tok/s | thr delta | prescription | action |
|---|---:|---:|---:|---:|---|---|
| `baseline` | 4648 | +0% | 86.2 | +0% | 📊 baseline |  |
| `seqs16` | 4664 | +0% | 86.2 | -0% | ⚪ no_change | config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing |
| `seqs256` | 4659 | +0% | 86.2 | -0% | ⚪ no_change | config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing |
| `tokens2048` | 4871 | +5% | 82.0 | -5% | ⚪ no_change | config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing |

## Concurrency c16

| config | P99 TTFT ms | P99 delta | throughput tok/s | thr delta | prescription | action |
|---|---:|---:|---:|---:|---|---|
| `baseline` | 40091 | +0% | 86.4 | +0% | 📊 baseline |  |
| `seqs16` | 40065 | -0% | 86.5 | +0% | ⚪ no_change | config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing |
| `seqs256` | 40093 | +0% | 86.4 | -0% | ⚪ no_change | config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing |
| `tokens2048` | 41504 | +4% | 83.0 | -4% | ⚪ no_change | config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing |

## Concurrency c32

| config | P99 TTFT ms | P99 delta | throughput tok/s | thr delta | prescription | action |
|---|---:|---:|---:|---:|---|---|
| `baseline` | 51937 | +0% | 86.4 | +0% | 📊 baseline |  |
| `seqs16` | 51920 | -0% | 86.4 | +0% | ⚪ no_change | config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing |
| `seqs256` | 51962 | +0% | 86.3 | -0% | ⚪ no_change | config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing |
| `tokens2048` | 53571 | +3% | 82.9 | -4% | ⚪ no_change | config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing |

## Prescription summary across all (config × concurrency) cells

- ⚪ **no_change**: 9 configs — config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing

## Verdict legend

- 🟢 **improvement** — RECOMMEND this config -- moves boundary toward safe interactive zone
- 🟦 **latency_tradeoff** — RECOMMEND for SLA-priority workloads (interactive UX over batch throughput)
- 🟪 **throughput_tradeoff** — RECOMMEND for offline/batch workloads (throughput over interactive UX)
- ⚪ **no_change** — config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing
- 🟢 **minor_improvement** — small movement only -- not a primary prescription
- 🟡 **minor_degradation** — do not change to this config
- 🔴 **unsafe** — AVOID this config -- destabilizes the workload
- ❓ **no_baseline** — baseline metrics invalid, cannot compare

## Caveats

- Each prescription is relative to the baseline config on this hardware and workload only.
- Customer-specific re-measurement is required before applying any prescription in production.
- Throughput trade-offs depend on whether the workload is interactive (SLA-priority) or offline (throughput-priority).
