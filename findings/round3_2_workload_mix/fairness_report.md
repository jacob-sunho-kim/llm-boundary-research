# AXCOB Workload Mix Fairness Report -- Round 3.2

> _Real production traffic is mixed: short and long requests share the same vLLM pool. Does a small fraction of long requests degrade the majority short-request user experience?_

Corpus: `h100_round3_2_mix_20260512`
Hardware: 1× H100 SXM5 (Llama 3.1 70B FP8, vLLM 0.19.1)

## Per-scenario measurement (short vs long split)

| scenario | request class | n | P99 TTFT ms | Mean TTFT ms | out tok/s |
|---|---|---:|---:|---:|---:|
| 100% short (baseline) | short | 200 | 360 | 328 | 438.8 |
| 100% long (baseline) | long | 20 | 1688 | 1214 | 147.6 |
| 90/10 mix -- short users | short | 200 | 1532 | 423 | 341.0 |
| 90/10 mix -- long users | long | 20 | 1795 | 1268 | 126.1 |
| 50/50 mix -- short users | short | 100 | 594 | 276 | 205.5 |
| 50/50 mix -- long users | long | 40 | 3202 | 2063 | 226.9 |

## Fairness analysis -- short user degradation under mix

**Baseline (100% short alone)**: short P99 TTFT = **360 ms**, throughput = **438.8 tok/s**

| mix ratio | short P99 (ms) | short P99 degradation factor | short throughput change | verdict |
|---|---:|---:|---:|---|
| 90/10 mix | 1532 | **4.3×** | -22.3% | 🔴 fairness breakdown (short users significantly impacted) |
| 50/50 mix | 594 | **1.7×** | -53.2% | 🟡 fairness risk (short users mildly degraded) |

**Baseline (100% long alone)**: long P99 TTFT = **1688 ms**

| mix ratio | long P99 (ms) | long P99 change factor |
|---|---:|---:|
| 90/10 mix | 1795 | 1.1× |
| 50/50 mix | 3202 | 1.9× |

## Operator prescription

- **Queue separation REQUIRED**: even a 10% long-request mix degraded short-user P99 by 4.3×.
- Apply admission control: input_tokens_lte=2000 → short queue; input_tokens_gt=2000 → long queue (separate vLLM pool).
- Cap concurrency per queue per the operator policy JSON.

## Caveats

- This measures mix at fixed ratios with random synthetic prompts. Customer workload mix differs.
- Both short and long benches run against the **same vLLM instance** (max_num_seqs=64).
- Mix-mode benches run as **parallel processes**; head-of-line blocking behavior depends on vLLM scheduler version (0.19.1 here).
- Effective mix ratio may differ from launched ratio because long requests take longer (rate vs share).
