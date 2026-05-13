#!/usr/bin/env python3
"""AXCOB Fairness Report: analyze Round 3.2 corpus by splitting short and long
metrics. Reviewer-locked structure: per-scenario short P99 vs long P99 + 
degradation factor vs baseline."""
import sys, json, glob
from pathlib import Path

def load_scenario(root: Path, label: str):
    f = root / f"axcob_{label}.json"
    if not f.exists():
        return None
    return json.loads(f.read_text())

def main():
    if len(sys.argv) != 2:
        print("Usage: generate_fairness_report.py <round3_2_dir>")
        sys.exit(1)
    root = Path(sys.argv[1])
    scenarios = {
        "scenario1_short_alone": "100% short (baseline)",
        "scenario2_long_alone": "100% long (baseline)",
        "scenario3_mix_short": "90/10 mix -- short users",
        "scenario3_mix_long": "90/10 mix -- long users",
        "scenario4_mix_heavy_short": "50/50 mix -- short users",
        "scenario4_mix_heavy_long": "50/50 mix -- long users",
    }
    data = {}
    for label, desc in scenarios.items():
        d = load_scenario(root, label)
        if d is None:
            continue
        data[label] = {"desc": desc, "data": d}

    # Build table
    out = root / "fairness_report.md"
    with open(out, "w") as fp:
        fp.write("# AXCOB Workload Mix Fairness Report -- Round 3.2\n\n")
        fp.write("> _Real production traffic is mixed: short and long requests share the same vLLM pool. "
                 "Does a small fraction of long requests degrade the majority short-request user experience?_\n\n")
        fp.write(f"Corpus: `{root.name}`\n")
        fp.write("Hardware: 1× H100 SXM5 (Llama 3.1 70B FP8, vLLM 0.19.1)\n\n")

        fp.write("## Per-scenario measurement (short vs long split)\n\n")
        fp.write("| scenario | request class | n | P99 TTFT ms | Mean TTFT ms | out tok/s |\n")
        fp.write("|---|---|---:|---:|---:|---:|\n")
        for label, entry in data.items():
            d = entry["data"]
            req_class = "short" if "short" in label else "long" if "long" in label else "?"
            fp.write(f"| {entry['desc']} | {req_class} | {d['completed']} | {d['p99_ttft_ms']:.0f} | "
                     f"{d['mean_ttft_ms']:.0f} | {d['output_throughput']:.1f} |\n")

        # Fairness analysis: degradation of short users from baseline
        fp.write("\n## Fairness analysis -- short user degradation under mix\n\n")
        s1 = data.get("scenario1_short_alone")
        s3s = data.get("scenario3_mix_short")
        s4s = data.get("scenario4_mix_heavy_short")
        if s1:
            base_p99 = s1["data"]["p99_ttft_ms"]
            base_thr = s1["data"]["output_throughput"]
            fp.write(f"**Baseline (100% short alone)**: short P99 TTFT = **{base_p99:.0f} ms**, throughput = **{base_thr:.1f} tok/s**\n\n")
            fp.write("| mix ratio | short P99 (ms) | short P99 degradation factor | short throughput change | verdict |\n")
            fp.write("|---|---:|---:|---:|---|\n")
            for tag, entry, mix_label in [(s3s, "90/10 mix", "90% short + 10% long"), (s4s, "50/50 mix", "50% short + 50% long")]:
                if tag is None:
                    continue
                p99 = tag["data"]["p99_ttft_ms"]
                thr = tag["data"]["output_throughput"]
                deg = p99 / max(base_p99, 1)
                thr_change_pct = (thr - base_thr) / max(base_thr, 1) * 100
                # Verdict
                if deg < 1.2:
                    verdict = "🟢 fairness OK (short users not materially degraded)"
                elif deg < 2.0:
                    verdict = "🟡 fairness risk (short users mildly degraded)"
                elif deg < 5.0:
                    verdict = "🔴 fairness breakdown (short users significantly impacted)"
                else:
                    verdict = "⚫ severe fairness breakdown (queue separation required)"
                fp.write(f"| {entry} | {p99:.0f} | **{deg:.1f}×** | {thr_change_pct:+.1f}% | {verdict} |\n")

        # Same for long
        s2 = data.get("scenario2_long_alone")
        s3l = data.get("scenario3_mix_long")
        s4l = data.get("scenario4_mix_heavy_long")
        if s2:
            fp.write(f"\n**Baseline (100% long alone)**: long P99 TTFT = **{s2['data']['p99_ttft_ms']:.0f} ms**\n\n")
            fp.write("| mix ratio | long P99 (ms) | long P99 change factor |\n")
            fp.write("|---|---:|---:|\n")
            base_p99 = s2["data"]["p99_ttft_ms"]
            for tag, entry in [(s3l, "90/10 mix"), (s4l, "50/50 mix")]:
                if tag is None:
                    continue
                p99 = tag["data"]["p99_ttft_ms"]
                deg = p99 / max(base_p99, 1)
                fp.write(f"| {entry} | {p99:.0f} | {deg:.1f}× |\n")

        # Operator prescription based on results
        fp.write("\n## Operator prescription\n\n")
        if s1 and s3s:
            deg_9010 = s3s["data"]["p99_ttft_ms"] / max(s1["data"]["p99_ttft_ms"], 1)
            if deg_9010 > 1.5:
                fp.write("- **Queue separation REQUIRED**: even a 10% long-request mix degraded short-user P99 by "
                         f"{deg_9010:.1f}×.\n")
                fp.write("- Apply admission control: input_tokens_lte=2000 → short queue; input_tokens_gt=2000 → long queue (separate vLLM pool).\n")
                fp.write("- Cap concurrency per queue per the operator policy JSON.\n")
            else:
                fp.write("- **Queue separation OPTIONAL** at this mix ratio: short P99 degraded by only "
                         f"{deg_9010:.1f}× under 10% long mix.\n")
                fp.write("- However: customer workloads with higher long-request share (>20%) may show different behavior — re-measure with customer prompt distribution.\n")

        # Caveats
        fp.write("\n## Caveats\n\n")
        fp.write("- This measures mix at fixed ratios with random synthetic prompts. Customer workload mix differs.\n")
        fp.write("- Both short and long benches run against the **same vLLM instance** (max_num_seqs=64).\n")
        fp.write("- Mix-mode benches run as **parallel processes**; head-of-line blocking behavior depends on vLLM scheduler version (0.19.1 here).\n")
        fp.write("- Effective mix ratio may differ from launched ratio because long requests take longer (rate vs share).\n")

    print(f"Wrote {out}")

if __name__ == "__main__":
    main()
