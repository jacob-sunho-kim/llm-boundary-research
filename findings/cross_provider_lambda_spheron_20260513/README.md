# Cross-Provider H100 SXM5 Replication — Spheron + Lambda

**Llama 3.1 70B FP8 serving boundary, measured on two H100 SXM5 cloud providers under matched vLLM 0.19.1 / Llama 70B FP8 / `vllm bench serve --dataset-name random` protocol.**

> _Personal research follow-up to the original 2026-05-12 Spheron measurement (`measurement_note.md`). Replicates the protocol on Lambda Cloud and compares boundary behavior under controlled conditions._

---

## Top-level finding

Under fresh-server conditions on both providers, the critical ctx 8K c=4→c=16 cells matched within ~1× P99 TTFT:

| Cell | Spheron baseline | Lambda Round 3.5 (n=3 trials mean, fresh restart) |
|---|---|---|
| ctx 8K c=4 | 4,607 ms / 83.0 tok/s | 4,637 ms / 85.4 tok/s (1.007× P99, COV 3.4%) |
| ctx 8K c=16 | 40,113 ms / 83.2 tok/s | 40,280 ms / 85.8 tok/s (1.004× P99, COV 0.0%) |

The ctx 28K long-context series (c=1/c=4/c=16/c=32) also matched within 0.95-1.00× P99 across providers.

## Four findings, separated

This folder contains four notes, separated because the confidence and the right framing differ.

| Doc | Finding | Confidence |
|---|---|---|
| [`reproduction_note.md`](./reproduction_note.md) | Cross-provider structural boundary reproduction (primary) | high |
| [`config_immobility_note.md`](./config_immobility_note.md) | Within-tested-knobs config immobility (Spheron 9/9 + Lambda 18/18 cells did not move the ctx 8K boundary) | high |
| [`server_state_drift_note.md`](./server_state_drift_note.md) | Warm-vs-fresh vLLM server state drift (observation, mechanism not attributed) | medium-high |
| [`fairness_replay_note.md`](./fairness_replay_note.md) | Mixed-workload fairness behavior is scheduler/runtime-sensitive | medium |

## What is here

```
cross_provider_lambda_spheron_20260513/
├── README.md                      ← this file
├── reproduction_note.md           ← primary finding
├── server_state_drift_note.md     ← secondary finding 1
├── fairness_replay_note.md        ← secondary finding 2
├── lambda_vs_spheron_summary.csv  ← per-cell numeric comparison (11 boundary cells)
├── lambda_fairness_comparison.csv ← fairness scenarios n=20 + n=100
├── round2_llama70b_lambda/        ← 11 raw bench JSONs + environment metadata
├── round3_2_mix_lambda/           ← Round 3.2 fairness n=20 raw JSONs
├── round3_2_n100_lambda/          ← Round 3.2 fairness n=100 raw JSONs
├── round3_5_repeatability_lambda/ ← Round 3.5 6 trials raw JSONs
└── round3_1_configsweep_lambda/   ← Round 3.1 config sweep raw JSONs (added when run completes)
```

## How to read

1. Start with [`reproduction_note.md`](./reproduction_note.md) for the primary finding.
2. If interested in the Lambda Round 2 vs Round 3.5 anomaly, read [`server_state_drift_note.md`](./server_state_drift_note.md). The Round 2 ctx 8K cells looked worse than Spheron under a ~60 min warm vLLM session; the gap disappeared after a fresh restart. Mechanism not attributed.
3. If interested in why mixed-workload fairness did not reproduce the same way the structural boundary did, read [`fairness_replay_note.md`](./fairness_replay_note.md). Spheron's 90/10 mix showed 4.3× short-user P99 degradation; Lambda's 90/10 (under both n=20 and n=100 long-arm) showed only 1.08×. Fairness behavior appears scheduler / runtime / arrival-pattern-sensitive.

## What this does *not* say

- Not universal across all H100 deployments.
- Not provider-agnostic across all cloud vendors.
- Not hardware-agnostic outside H100 SXM5 80 GB HBM3.
- Not vLLM-version-agnostic outside 0.19.1.
- Not workload-agnostic outside `dataset-name random`.
- Mechanism behind Server State Drift is not attributed.

## Methodology pre-flight checklist used (for any future replication)

1. **Bench client must be instance-local** (`base_url = http://localhost:8000`) on both providers. Network artifacts must not contaminate single-stream baselines.
2. **vLLM server state must be controlled.** Fresh restart between cross-provider comparison runs. Document server uptime.
3. **Sample size for tail metrics must be n ≥ 100.** P99 with n=20 is high-variance. Label n<100 results as `preliminary`.
4. **Driver / CUDA / Torch version differences are acceptable** but must be recorded in environment metadata.
5. **Source label** every JSON with `measured_by_axcob` (or equivalent provenance tag).

## Source labels

All numeric values in this folder carry `measured_by_axcob` as the data provenance tag. This is a technical label that means "the file was produced by the measurement scripts in this repo, not from a vendor benchmark or a public dataset." It is not a company endorsement; it is a reproducibility marker.

## License

Code under MIT. Data under CC-BY-4.0. Same as the rest of this repo.

## Contact for replication discussion

Open an issue on this repository, or LinkedIn DM to the author.

---

_Last updated 2026-05-13._
