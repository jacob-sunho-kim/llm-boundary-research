# Mixed-Workload Fairness — Cross-Provider + Sample-Size Observation

_Personal research observation from the 2026-05-13 cross-provider sprint. Primary finding (cross-provider boundary reproduction) is in `reproduction_note.md`. This note documents fairness behavior that did **not** reproduce the same way the structural boundary did._

## What we observed

Same vLLM 0.19.1, same Llama 3.1 70B FP8, same `vllm bench serve --dataset-name random` protocol, two providers, two sample sizes for the long arm.

### Lambda — both n=20 (Round 3.2) and n=100 (Round 3.2 rerun)

| Scenario | Long-arm n | short P99 | long P99 | short degradation | long degradation |
|---|---:|---:|---:|---:|---:|
| short alone | 200 / 200 | 335 / 334 ms | — | 1.00× | — |
| long alone | 20 / 100 | — | 1,393 / **1,633** ms | — | 1.00× / 1.00× |
| 90/10 mix | 200 short, 20 / 100 long | 371 / **361** ms | 1,824 / **1,815** ms | 1.107× / **1.080×** | 1.309× / **1.111×** |
| 50/50 mix | 100 short, 40 long | 905 / **915** ms | 3,046 / **3,170** ms | 2.701× / **2.740×** | 1.804× / **1.942×** |

**Lambda n=100 rerun confirms**: the 90/10 mix short-degradation stayed at 1.08× (not a sample-size effect). The 50/50 mix short-degradation stayed at 2.74×. The Lambda fairness *pattern* is real, not a small-sample artifact.

### Spheron baseline (Round 3.2 — n=20 only)

| Scenario | Long-arm n | short P99 | long P99 | short degradation |
|---|---:|---:|---:|---:|
| short alone | — | 360 ms | — | 1.00× |
| long alone | 20 | — | 1,688 ms | — |
| 90/10 mix | 200 / 20 | **1,532 ms** | 1,795 ms | **4.26×** |
| 50/50 mix | 100 / 40 | 594 ms | (not recorded with the same shape) | 1.65× |

### Cross-provider fairness contrast

| Mix ratio | Spheron n=20 short degradation | Lambda n=100 short degradation | Δ |
|---|---:|---:|---|
| 90/10 | **4.26×** | **1.08×** | 4.0× different magnitude |
| 50/50 | 1.65× | **2.74×** | 1.7× different, inverted direction |

**The fairness trigger point is provider-sensitive.** Spheron's worst-case mix was 90/10; Lambda's worst-case mix was 50/50.

## Why this differs from the structural boundary

The structural boundary in `reproduction_note.md` reproduced almost exactly between providers under fresh-server conditions. The fairness behavior did not. Hypothesis: boundary is dominated by per-request prefill cost + GPU memory pressure (relatively environment-independent given matched chip / model / engine), while fairness is dominated by scheduler decisions under contention (more sensitive to small differences in scheduler state, driver/CUDA combination, and arrival-pattern timing).

Hypothesis, not confirmed mechanism.

## Sample-size sensitivity (the n=20 → n=100 finding)

Lambda's long-alone P99 went from 1,393 ms (n=20) to 1,633 ms (n=100). The n=20 baseline was a 15 % underestimate. **However**, the 90/10 short-degradation ratio was nearly unchanged across n=20 and n=100 (1.107× → 1.080×), as was the 50/50 ratio (2.701× → 2.740×). Sample size affected the baseline long-alone P99 but not the relative degradation ratios.

The Spheron n=100 rerun was **not yet performed**. Strictly, the Spheron 4.26× short degradation needs n=100 confirmation before being treated as the population value. The Spheron number is marked **preliminary** in this report.

## What this is *not*

- ❌ Not a claim that fairness breaks down universally.
- ❌ Not a claim that vLLM has a fairness bug.
- ❌ Not a claim that Spheron's scheduler is worse or that Lambda's is better.
- ❌ Not an indictment of either provider.

## Methodology takeaway

For any tail / P99 / fairness claim:

1. **Sample size for tail metrics must be n ≥ 100 on the contested arm.** n=20 long-arm baseline was a 15% underestimate.
2. **Fairness results do not necessarily generalize across providers or runtimes** even when the structural boundary does.
3. Mixed-workload mix ratios should be swept (90/10, 80/20, 70/30, 50/50, etc.) rather than relying on a single mix ratio.

## Suggested follow-up

1. Spheron n=100 rerun (90/10 + 50/50) to verify Spheron's 4.26× 90/10 short-degradation under tighter CI.
2. Alternate fairness-mix designs.
3. Schedule + arrival-pattern controls: same n, varied request inter-arrival times.

Out of scope for this sprint.

## Status

- Lambda n=20 + n=100 fairness data: complete (raw JSONs in `round3_2_mix_lambda/` and `round3_2_n100_lambda/`).
- Spheron n=20 fairness data: 2026-05-12 measurement (preliminary).
- Spheron n=100 rerun: not measured.
- Cross-provider fairness comparison: **provisional** (limited by Spheron n=20).
- Public-share readiness: medium, with explicit caveats.

---

_Source label: `measured_by_axcob`. Raw artifacts in `round3_2_mix_lambda/` (Lambda n=20) and `round3_2_n100_lambda/` (Lambda n=100). 2026-05-13._
