#!/usr/bin/env python3
"""Generate Qwen vs Llama side-by-side Boundary Map comparison + customer one-pager."""
import json, glob
from pathlib import Path
from collections import defaultdict

ROUND1 = Path("measured_runs/h100_round1_qwen32b_20260512")
ROUND2 = Path("measured_runs/h100_round2_llama70b_20260512")
OUT_DIR = Path("measured_runs/h100_comparison_20260512")
OUT_DIR.mkdir(exist_ok=True)

# Load both corpora
r1 = json.loads((ROUND1 / "boundary_map.json").read_text())
r2 = json.loads((ROUND2 / "boundary_map.json").read_text())

def get_by_ctx_conc(configs, ctx, conc):
    """Find config matching input_len approx + concurrency."""
    for c in configs:
        if abs(c["input_len"] - ctx) < 5 and c["concurrency"] == conc:
            return c
    return None

VERDICT_ICONS = {"recommended": "🟢", "degraded": "🟡", "unfit": "🔴", "infeasible": "⚫"}

# Comparison map
comp_path = OUT_DIR / "qwen_vs_llama_comparison.md"
with open(comp_path, "w") as fp:
    fp.write("# Model Comparison: Qwen 2.5 32B BF16 vs Llama 3.1 70B FP8 on 1× H100 SXM5\n\n")
    fp.write("> _Single-stream tests are not production tests. This measurement framework finds the boundary where LLM serving "
             "becomes slow, unstable, or economically inefficient under real concurrency._\n\n")
    fp.write("## Methodology\n\n")
    fp.write("- Hardware: 1× NVIDIA H100 SXM5 80GB HBM3 (Spheron Dedicated)\n")
    fp.write("- Engine: vLLM 0.19.1 + FlashAttention v3\n")
    fp.write("- Models: Qwen 2.5 32B Instruct BF16 / RedHatAI Meta Llama 3.1 70B Instruct FP8\n")
    fp.write("- Llama KV cache dtype: FP8 (halved KV size)\n")
    fp.write("- Llama max_num_seqs: 64 (default 1024 OOMs on 80GB)\n")
    fp.write("- vLLM bench serve, `--dataset-name random`, prefix cache ON (vLLM default)\n")
    fp.write("- Source label: `measured_by_axcob`\n\n")

    fp.write("## Side-by-side Boundary Map\n\n")
    fp.write("| context | concurrency | Qwen 32B BF16 | Llama 70B FP8 |\n")
    fp.write("|---|---:|---|---|\n")

    # Pair workloads roughly
    # Qwen "short" 128/64 vs Llama "ctx1k" 1024/256 -- not exact, use 1K row only for Llama
    # Qwen "long" 2048/256 vs Llama "ctx1k" or note difference
    pairs = [
        ("128 in / 64 out", [("Qwen short_c", 128, [1, 4, 16, 64])]),
        ("1K in / 256 out", [("Llama ctx1k_c", 1024, [1, 4, 16, 64])]),
        ("2K in / 256 out", [("Qwen long_c", 2048, [1, 4, 16, 64])]),
        ("8K in / 256 out", [("Llama ctx8k_c", 8192, [1, 4, 16])]),
        ("28K in / 256 out", [("Llama ctx28k_c", 28672, [1, 4])]),
    ]

    # Build a unified comparison: same context+conc rows where data exists
    # Simpler: list all measured configs with verdict
    fp.write("### Qwen 2.5 32B BF16\n\n")
    fp.write("| input | output | conc | P99 TTFT ms | out tok/s | verdict |\n")
    fp.write("|---:|---:|---:|---:|---:|---|\n")
    for c in r1["configs"]:
        emoji = VERDICT_ICONS.get(c["verdict"], "❓")
        fp.write(f"| {c['input_len']} | {c['output_len']} | {c['concurrency']} | {c['ttft_p99_ms']:.0f} | {c['out_tok_per_s']:.1f} | {emoji} {c['verdict']} |\n")

    fp.write("\n### Llama 3.1 70B FP8\n\n")
    fp.write("| input | output | conc | P99 TTFT ms | out tok/s | verdict |\n")
    fp.write("|---:|---:|---:|---:|---:|---|\n")
    for c in r2["configs"]:
        emoji = VERDICT_ICONS.get(c["verdict"], "❓")
        fp.write(f"| {c['input_len']} | {c['output_len']} | {c['concurrency']} | {c['ttft_p99_ms']:.0f} | {c['out_tok_per_s']:.1f} | {emoji} {c['verdict']} |\n")

    fp.write("\n## Verdict tally comparison\n\n")
    r1_tally = defaultdict(int)
    r2_tally = defaultdict(int)
    for c in r1["configs"]: r1_tally[c["verdict"]] += 1
    for c in r2["configs"]: r2_tally[c["verdict"]] += 1
    fp.write("| verdict | Qwen 32B BF16 | Llama 70B FP8 |\n")
    fp.write("|---|---:|---:|\n")
    for v in ["recommended", "degraded", "unfit", "infeasible"]:
        emoji = VERDICT_ICONS.get(v, "❓")
        fp.write(f"| {emoji} {v} | {r1_tally[v]} / {len(r1['configs'])} | {r2_tally[v]} / {len(r2['configs'])} |\n")

    fp.write("\n## Key cross-model finding\n\n")
    fp.write("Under our measured configurations, the **Llama 70B FP8 serving boundary was significantly narrower "
             "than the Qwen 32B BF16 boundary on the same H100 SXM5 class hardware**. "
             "This suggests that model choice materially changes the safe operating zone and must be measured rather than assumed.\n\n")
    fp.write("- **Qwen 32B BF16**: short-context (128 in) recommended up to c64; long-context (2K in) recommended up to c4.\n")
    fp.write("- **Llama 70B FP8**: 1K context recommended up to c4; 8K context recommended only at c1; 28K context degraded even at c1.\n\n")

    fp.write("## Caveats\n\n")
    fp.write("- These models have different parameter counts (32B vs 70B), different quantization (BF16 vs FP8), "
             "different architectures, and different tokenizers. The comparison shows operating-boundary differences, "
             "**not** model-quality differences.\n")
    fp.write("- Different KV cache dtypes (Qwen: auto = BF16; Llama: FP8) and different max_num_seqs (default 1024 vs 64) "
             "due to memory constraints.\n")
    fp.write("- Both runs on 1× H100 SXM5 (Spheron Dedicated). Other providers / vLLM versions / configs may differ.\n")

print(f"Wrote {comp_path}")
