# AXCOB Admission Control Recommendations

> _Concrete cap/route rules an operator can apply to vLLM/SGLang based on the measured boundary map._

Corpus: `h100_round2_llama70b_20260512`

## Per-workload admission policy

| workload | concurrency cap (interactive) | first unsafe | policy actions |
|---|---:|---:|---|
| input=1023 output=256 | 4 | 64 | SET_CONCURRENCY_CAP_INTERACTIVE: 4 (per workload input=1023 output=256)<br/>ROUTE_OVERFLOW_TO_ASYNC: requests above cap should be queued or rejected |
| input=8191 output=256 | 1 | 16 | SET_CONCURRENCY_CAP_INTERACTIVE: 1 (per workload input=8191 output=256)<br/>ROUTE_OVERFLOW_TO_ASYNC: requests above cap should be queued or rejected |
| input=28671 output=256 | 1 | 4 | SET_CONCURRENCY_CAP_INTERACTIVE: 1 (per workload input=28671 output=256)<br/>WARN: unsafe boundary at concurrency 4 (within 4x of cap)<br/>ROUTE_OVERFLOW_TO_ASYNC: requests above cap should be queued or rejected |

## Throughput-ceiling rejection rules

- **input=8191 output=256**: REJECT or DEFER input=8191 output=256 requests beyond concurrency=4 — no throughput gain, P99 TTFT explodes 8.7x
- **input=28671 output=256**: REJECT or DEFER input=28671 output=256 requests beyond concurrency=1 — no throughput gain, P99 TTFT explodes 8.0x
- **input=28671 output=256**: REJECT or DEFER input=28671 output=256 requests beyond concurrency=4 — no throughput gain, P99 TTFT explodes 2.7x

## Operator implementation hints (vLLM)

- Set `--max-num-seqs <cap>` to the smallest cap across served workloads, OR run multiple vLLM instances per workload class with workload-specific caps.
- Implement at the gateway layer: classify requests by approximate input length, route to the correct vLLM pool.
- Add overflow timeout: reject or queue-with-feedback requests when the active workload is at cap; do not silently degrade.
- Monitor P99 TTFT per workload class; alert when crossing 2s (degraded) or 8s (unfit) thresholds.

## Caveats

- Policy derived from synthetic-benchmark boundaries; customer-workload re-measurement is required before production.
- Caps shown are for **interactive UX SLA** (P99 TTFT < 2s). Offline/batch workloads can use higher caps.
