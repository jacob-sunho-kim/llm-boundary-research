# Model Comparison: Qwen 2.5 32B BF16 vs Llama 3.1 70B FP8 on 1× H100 SXM5

> _Single-stream tests are not production tests. This measurement framework finds the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency._

## Methodology

- Hardware: 1× NVIDIA H100 SXM5 80GB HBM3 (Spheron Dedicated)
- Engine: vLLM 0.19.1 + FlashAttention v3
- Models: Qwen 2.5 32B Instruct BF16 / RedHatAI Meta Llama 3.1 70B Instruct FP8
- Llama KV cache dtype: FP8 (halved KV size)
- Llama max_num_seqs: 64 (default 1024 OOMs on 80GB)
- vLLM bench serve, `--dataset-name random`, prefix cache ON (vLLM default)
- Source label: `measured_by_axcob`

## Side-by-side Boundary Map

| context | concurrency | Qwen 32B BF16 | Llama 70B FP8 |
|---|---:|---|---|
### Qwen 2.5 32B BF16

| input | output | conc | P99 TTFT ms | out tok/s | verdict |
|---:|---:|---:|---:|---:|---|
| 128 | 64 | 1 | 41 | 41.2 | 🟢 recommended |
| 128 | 64 | 4 | 138 | 161.6 | 🟢 recommended |
| 128 | 64 | 16 | 89 | 382.2 | 🟢 recommended |
| 128 | 64 | 64 | 229 | 1731.7 | 🟢 recommended |
| 2048 | 256 | 1 | 231 | 40.2 | 🟢 recommended |
| 2048 | 256 | 4 | 814 | 137.8 | 🟢 recommended |
| 2048 | 256 | 16 | 3248 | 346.5 | ❓ unsafe |
| 2048 | 256 | 64 | 24971 | 399.1 | ⚫ infeasible |

### Llama 3.1 70B FP8

| input | output | conc | P99 TTFT ms | out tok/s | verdict |
|---:|---:|---:|---:|---:|---|
| 1023 | 256 | 1 | 162 | 37.1 | 🟢 recommended |
| 1023 | 256 | 4 | 623 | 131.5 | 🟢 recommended |
| 1023 | 256 | 16 | 5458 | 321.4 | 🟡 degraded |
| 1023 | 256 | 64 | 15625 | 541.9 | 🔴 unfit |
| 8191 | 256 | 1 | 1170 | 31.8 | 🟢 recommended |
| 8191 | 256 | 4 | 4607 | 83.0 | 🟡 degraded |
| 8191 | 256 | 16 | 40113 | 83.2 | 🔴 unfit |
| 28671 | 256 | 1 | 5362 | 20.4 | 🟡 degraded |
| 28671 | 256 | 4 | 42752 | 20.5 | 🔴 unfit |
| 28671 | 256 | 16 | 116573 | 20.5 | ⚫ infeasible |
| 28671 | 256 | 32 | 116485 | 20.5 | ⚫ infeasible |

## Verdict tally comparison

| verdict | Qwen 32B BF16 | Llama 70B FP8 |
|---|---:|---:|
| 🟢 recommended | 6 / 8 | 3 / 11 |
| 🟡 degraded | 0 / 8 | 3 / 11 |
| 🔴 unfit | 0 / 8 | 3 / 11 |
| ⚫ infeasible | 1 / 8 | 2 / 11 |

## Key cross-model finding

Under our measured configurations, the **Llama 70B FP8 serving boundary was significantly narrower than the Qwen 32B BF16 boundary on the same H100 SXM5 class hardware**. This suggests that model choice materially changes the safe operating zone and must be measured rather than assumed.

- **Qwen 32B BF16**: short-context (128 in) recommended up to c64; long-context (2K in) recommended up to c4.
- **Llama 70B FP8**: 1K context recommended up to c4; 8K context recommended only at c1; 28K context degraded even at c1.

## Caveats

- These models have different parameter counts (32B vs 70B), different quantization (BF16 vs FP8), different architectures, and different tokenizers. The comparison shows operating-boundary differences, **not** model-quality differences.
- Different KV cache dtypes (Qwen: auto = BF16; Llama: FP8) and different max_num_seqs (default 1024 vs 64) due to memory constraints.
- Both runs on 1× H100 SXM5 (Spheron Dedicated). Other providers / vLLM versions / configs may differ.
