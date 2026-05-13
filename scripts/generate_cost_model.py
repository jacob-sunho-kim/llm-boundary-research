#!/usr/bin/env python3
"""AXCOB Cost Model v0: compute cost per 1M output tokens for each config.

Maps boundary maps + GPU hourly price -> economic verdict per config.
Key insight: throughput-ceiling boundaries have same cost/token but worse UX.
"""
import sys, json, glob, csv
from pathlib import Path

# Hardware cost defaults (configurable per AXCOB no-hardcoded-prices rule)
DEFAULT_HARDWARE_PRICES = {
    "spheron_h100_sxm5_dedicated": 3.70,  # USD/hr - 2026-05-12 quoted
    "spheron_h100_sxm5_spot": 1.66,       # USD/hr - same source
    "lambda_h100_sxm5_dedicated": 3.99,   # USD/hr - Lambda quoted
    "lambda_h100_pcie_dedicated": 2.49,   # USD/hr - Lambda standard
}

def cost_per_1m_output(output_tok_per_s, hourly_usd):
    """USD per 1M output tokens."""
    if output_tok_per_s <= 0:
        return float("inf")
    tokens_per_hour = output_tok_per_s * 3600
    return hourly_usd / tokens_per_hour * 1_000_000

def main():
    if len(sys.argv) < 2:
        print("Usage: generate_cost_model.py <round_dir> [hardware_key]")
        print(f"  hardware keys: {list(DEFAULT_HARDWARE_PRICES.keys())}")
        sys.exit(1)
    
    root = Path(sys.argv[1])
    hw_key = sys.argv[2] if len(sys.argv) > 2 else "spheron_h100_sxm5_dedicated"
    hourly = DEFAULT_HARDWARE_PRICES[hw_key]
    
    files = sorted(glob.glob(str(root / "axcob_*.json")))
    if not files:
        print(f"No JSON files found in {root}")
        sys.exit(1)
    
    rows = []
    for f in files:
        d = json.loads(Path(f).read_text())
        label = Path(f).stem.replace("axcob_", "")
        in_tok = d["total_input_tokens"] // max(d["completed"], 1)
        out_tok = d["total_output_tokens"] // max(d["completed"], 1)
        out_thr = d["output_throughput"]
        total_thr = d["total_token_throughput"]
        cost_per_1m_out = cost_per_1m_output(out_thr, hourly)
        cost_per_1m_total = cost_per_1m_output(total_thr, hourly)
        rows.append({
            "label": label,
            "input_len": in_tok,
            "output_len": out_tok,
            "concurrency": d["max_concurrency"],
            "out_tok_per_s": round(out_thr, 1),
            "total_tok_per_s": round(total_thr, 1),
            "p99_ttft_ms": round(d["p99_ttft_ms"], 0),
            "hardware": hw_key,
            "hourly_usd": hourly,
            "cost_per_1m_output_tokens_usd": round(cost_per_1m_out, 3),
            "cost_per_1m_total_tokens_usd": round(cost_per_1m_total, 3),
        })
    
    rows.sort(key=lambda r: (r["input_len"], r["concurrency"]))
    
    # CSV
    csv_path = root / "cost_model.csv"
    with open(csv_path, "w") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    
    # Markdown
    md_path = root / "cost_model.md"
    with open(md_path, "w") as fp:
        fp.write(f"# AXCOB Cost Model -- {root.name}\n\n")
        fp.write("> _Cost per token is the same at the throughput ceiling, but UX collapses. "
                 "Adding concurrency past the boundary wastes money on bad UX without economic gain._\n\n")
        fp.write(f"Hardware: `{hw_key}` @ **${hourly:.2f}/hour**\n\n")
        fp.write("## Cost per 1M tokens by config\n\n")
        fp.write("| label | input | output | conc | out tok/s | $ / 1M out tokens | $ / 1M total tokens | P99 TTFT ms |\n")
        fp.write("|---|---:|---:|---:|---:|---:|---:|---:|\n")
        for r in rows:
            fp.write(f"| {r['label']} | {r['input_len']} | {r['output_len']} | {r['concurrency']} | "
                     f"{r['out_tok_per_s']} | ${r['cost_per_1m_output_tokens_usd']:.3f} | "
                     f"${r['cost_per_1m_total_tokens_usd']:.3f} | {r['p99_ttft_ms']:.0f} |\n")
        
        # Detect throughput-ceiling pairs and show cost waste
        fp.write("\n## Throughput-ceiling cost analysis\n\n")
        fp.write("Adjacent concurrency levels with same throughput but higher latency = wasted concurrency cost.\n\n")
        fp.write("| workload | from c → to c | cost/token change | P99 TTFT change | verdict |\n")
        fp.write("|---|---|---:|---:|---|\n")
        groups = {}
        for r in rows:
            key = (r["input_len"], r["output_len"])
            groups.setdefault(key, []).append(r)
        for key, configs in sorted(groups.items()):
            configs.sort(key=lambda r: r["concurrency"])
            for i in range(len(configs) - 1):
                lo, hi = configs[i], configs[i+1]
                cost_lo = lo["cost_per_1m_output_tokens_usd"]
                cost_hi = hi["cost_per_1m_output_tokens_usd"]
                if cost_lo <= 0 or cost_hi <= 0:
                    continue
                cost_change = (cost_hi - cost_lo) / cost_lo * 100
                ttft_change = (hi["p99_ttft_ms"] - lo["p99_ttft_ms"]) / max(lo["p99_ttft_ms"], 1) * 100
                # Cost change small but TTFT change large = wasted concurrency
                if abs(cost_change) < 5 and ttft_change > 50:
                    verdict = "🔴 wasted concurrency (no cost gain, bad UX)"
                elif cost_change < -20:
                    verdict = "🟢 better cost efficiency"
                elif cost_change > 20 and ttft_change < 50:
                    verdict = "🟡 higher cost, modest UX impact"
                else:
                    verdict = "⚪ similar"
                fp.write(f"| in={lo['input_len']} out={lo['output_len']} | c{lo['concurrency']} → c{hi['concurrency']} | "
                         f"{cost_change:+.1f}% | {ttft_change:+.1f}% | {verdict} |\n")
        
        fp.write("\n## Caveats\n\n")
        fp.write(f"- GPU hourly price `${hourly:.2f}/hour` is a 2026-05-12 quoted reference; actual customer cost varies by provider, region, commitment.\n")
        fp.write("- Cost is computed as `hourly_price / output_tok_per_s / 3600 * 1M` (output-token-based; total-token-based shown separately).\n")
        fp.write("- Does not include amortized model loading, idle time, GPU underutilization between bursts.\n")
        fp.write("- Synthetic benchmark; customer workload cost requires re-measurement.\n")
    
    # Console
    print(f"\n=== Cost Model: {root.name} (hardware={hw_key}, ${hourly:.2f}/hr) ===")
    for r in rows:
        print(f"  {r['label']:<25} c{r['concurrency']:<3} ${r['cost_per_1m_output_tokens_usd']:>7.3f}/1M out tokens (P99 {r['p99_ttft_ms']:.0f}ms)")
    print(f"\nSaved:")
    print(f"  {csv_path}")
    print(f"  {md_path}")

if __name__ == "__main__":
    main()
