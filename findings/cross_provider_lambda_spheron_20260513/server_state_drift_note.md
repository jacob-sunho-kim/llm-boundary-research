# Server State Drift — Observation

_Personal research observation from the 2026-05-13 cross-provider sprint. Primary finding (cross-provider boundary reproduction) is in `reproduction_note.md`. This note documents an unexpected side-observation._

## What we observed

A single Lambda H100 SXM5 instance ran the full Round 2 (11-cell boundary sweep) and Round 3.2 (mixed-workload fairness) over ~60 minutes of vLLM server uptime. The Round 2 ctx 8K c=4/c=16 cells showed degraded P99 TTFT relative to the Spheron baseline.

After Round 3.5 restarted the same vLLM server with identical args (and on the same Lambda instance), the ctx 8K critical pair matched the Spheron baseline.

| Cell | Spheron (fresh server) | Lambda Round 2 (~60 min uptime) | Lambda Round 3.5 (fresh restart, n=3 mean) |
|---|---|---|---|
| ctx 8K c=4 P99 | 4,607 ms | **11,565 ms (2.51× worse)** | **4,637 ms (1.007× of Spheron)** |
| ctx 8K c=16 P99 | 40,113 ms | **54,382 ms (1.36× worse)** | **40,280 ms (1.004× of Spheron)** |
| Throughput c=4 / c=16 | 83.0 / 83.2 tok/s | 71.6 / 71.6 tok/s | 85.4 / 85.8 tok/s |
| Round 3.5 COV | — | — | c=4: 3.4%, c=16: 0.0% |

**The same hardware, same model, same engine, same workload produced different boundary severity between fresh-restart and warm vLLM server states on the same physical instance.**

A cross-check: Lambda Round 2 ctx 28K cells (c=1, c=4, c=16, c=32) **all** matched Spheron within 0.95-1.00× even under warm-server conditions. The drift specifically affected the ctx 8K mid-context region, not the long-context region.

## Hypothesis space (none confirmed)

Mechanism is **not attributed**. Candidates (no claim is being made):

- vLLM internal KV / block allocator state accumulation
- Scheduler queue / chunked-prefill internal state
- Prefix cache state (vLLM default ON)
- CUDA memory pool fragmentation
- Memory allocator fragmentation at the process level
- GPU thermal / power-envelope drift
- Cumulative effect of preceding bench cells on the same long-lived server
- Other vLLM 0.19.1-specific runtime state

To attribute would require:

- DCGM / Nsight profiling under both warm and fresh states
- vLLM internal scheduler counters / metrics
- Controlled sequence reproduction (fresh → heavy stress → critical pair) on multiple providers

## What this is *not*

- ❌ Not a claim that vLLM has a memory leak.
- ❌ Not a claim that KV cache fragmentation caused the drift.
- ❌ Not a claim that fresh restart "fixes" production.
- ❌ Not a claim that all vLLM deployments exhibit the same drift over the same window.
- ❌ Not a Lambda-specific finding (Lambda was the instance we happened to observe it on).

## Why it matters operationally

Production LLM servers do not stay in a fresh-restart state. They accumulate request history, KV cache pressure, scheduler state, and possibly OS / driver / runtime state over hours of mixed traffic. A boundary measured at server fresh-start may not represent the boundary the same server actually exhibits after T hours of production load.

## A methodology recommendation for cross-provider replications

If you compare two providers' serving boundary numbers:

1. Restart vLLM between cross-provider comparison runs.
2. Document server uptime per cell.
3. If a divergence appears that does not match the workload mix, suspect server-state effects before suspecting hardware / driver differences.

## Suggested follow-up

1. Controlled reproduction on a single instance: fresh → 60 min of heavy ctx 28K cells → critical pair. Does drift reproduce on Lambda?
2. Same experiment on Spheron (or a third H100 SXM5 provider).
3. DCGM / Nsight profiling under both states.
4. vLLM internal counter capture per cell.

Out of scope for this sprint; tracked for future measurement work.

## Status

- Lambda warm-vs-fresh divergence: **observed and recorded** (raw JSONs in `round2_llama70b_lambda/` and `round3_5_repeatability_lambda/`).
- Mechanism: **not attributed**.
- Cross-provider drift reproducibility: **not yet tested** outside Lambda.
- Public-share readiness: medium. Honest framing required.

---

_Source label: `measured_by_axcob`. Raw artifacts in this folder's `round2_llama70b_lambda/` (warm) and `round3_5_repeatability_lambda/` (fresh) subdirectories. 2026-05-13._
