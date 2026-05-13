#!/usr/bin/env python3
"""AXCOB Prescription Map generator: reads Round 3.1 config-sweep corpus,
computes baseline-vs-config deltas, assigns prescription verdicts.

Prescription verdicts:
- improvement       : P99 TTFT drops >=50% with throughput drop <20% (or throughput up)
- latency_tradeoff  : P99 TTFT drops >=30% but throughput drops 20-50%
- throughput_tradeoff: throughput up >20% with P99 TTFT up <50%
- no_change         : P99 TTFT delta within +/-15%
- unsafe            : OOM, request failure, or P99/throughput severely degraded
"""
import sys, json, glob, csv
from pathlib import Path

# Baseline label expected
BASELINE_LABEL = "baseline"

def classify_prescription(baseline, candidate):
    """Compare candidate config vs baseline -> prescription category."""
    if candidate.get("n_failed", 0) > 0:
        return "unsafe", "request_failures"
    if baseline["ttft_p99_ms"] <= 0:
        return "no_baseline", "baseline_invalid"
    p99_delta = (candidate["ttft_p99_ms"] - baseline["ttft_p99_ms"]) / baseline["ttft_p99_ms"]
    if baseline["out_tok_per_s"] <= 0:
        thr_delta = 0
    else:
        thr_delta = (candidate["out_tok_per_s"] - baseline["out_tok_per_s"]) / baseline["out_tok_per_s"]
    # Improvement: P99 down >=50% AND throughput not catastrophic
    if p99_delta <= -0.5 and thr_delta >= -0.2:
        return "improvement", f"P99 -{abs(p99_delta)*100:.0f}%, throughput {thr_delta*100:+.0f}%"
    # Latency tradeoff: P99 down >=30% but throughput dropped 20-50%
    if p99_delta <= -0.3 and -0.5 <= thr_delta < -0.2:
        return "latency_tradeoff", f"P99 -{abs(p99_delta)*100:.0f}% at cost of throughput {thr_delta*100:+.0f}%"
    # Throughput tradeoff: throughput up significantly with modest P99 increase
    if thr_delta >= 0.2 and p99_delta <= 0.5:
        return "throughput_tradeoff", f"throughput +{thr_delta*100:.0f}%, P99 {p99_delta*100:+.0f}%"
    # Severely worse: P99 doubled or throughput halved
    if p99_delta >= 1.0 or thr_delta <= -0.5:
        return "unsafe", f"P99 {p99_delta*100:+.0f}%, throughput {thr_delta*100:+.0f}%"
    # No meaningful change
    if abs(p99_delta) < 0.15:
        return "no_change", f"P99 {p99_delta*100:+.0f}% (within ±15%)"
    # Partial — small movement
    if p99_delta < 0:
        return "minor_improvement", f"P99 {p99_delta*100:+.0f}%"
    return "minor_degradation", f"P99 {p99_delta*100:+.0f}%, throughput {thr_delta*100:+.0f}%"

PRESCRIPTION_ACTION = {
    "improvement": "RECOMMEND this config -- moves boundary toward safe interactive zone",
    "latency_tradeoff": "RECOMMEND for SLA-priority workloads (interactive UX over batch throughput)",
    "throughput_tradeoff": "RECOMMEND for offline/batch workloads (throughput over interactive UX)",
    "no_change": "config-level knob does not move this boundary -- consider queue split / multi-GPU / model routing",
    "minor_improvement": "small movement only -- not a primary prescription",
    "minor_degradation": "do not change to this config",
    "unsafe": "AVOID this config -- destabilizes the workload",
    "no_baseline": "baseline metrics invalid, cannot compare",
}

def main():
    if len(sys.argv) != 2:
        print("Usage: generate_prescription.py <round3_dir>")
        sys.exit(1)
    root = Path(sys.argv[1])
    files = sorted(glob.glob(str(root / "axcob_*.json")))
    if not files:
        print(f"No JSON files found in {root}")
        sys.exit(1)
    # Parse each JSON; label format: axcob_{config}_in{inlen}_c{conc}.json
    rows = []
    for f in files:
        d = json.loads(Path(f).read_text())
        stem = Path(f).stem.replace("axcob_", "")
        parts = stem.rsplit("_c", 1)
        if len(parts) != 2:
            continue
        prefix, conc_s = parts
        prefix_parts = prefix.rsplit("_in", 1)
        config_label = prefix_parts[0]
        inlen = int(prefix_parts[1]) if len(prefix_parts) > 1 else d["total_input_tokens"] // max(d["completed"], 1)
        conc = int(conc_s)
        rows.append({
            "config_label": config_label,
            "input_len": inlen,
            "concurrency": conc,
            "ttft_p99_ms": d["p99_ttft_ms"],
            "ttft_mean_ms": d["mean_ttft_ms"],
            "tpot_mean_ms": d["mean_tpot_ms"],
            "out_tok_per_s": d["output_throughput"],
            "total_tok_per_s": d["total_token_throughput"],
            "n_failed": d["failed"],
            "n_completed": d["completed"],
        })
    # Group by concurrency -- compare configs at each conc level vs baseline
    by_conc = {}
    for r in rows:
        by_conc.setdefault(r["concurrency"], []).append(r)
    prescription_results = []
    for conc, configs in sorted(by_conc.items()):
        baseline_row = next((c for c in configs if c["config_label"] == BASELINE_LABEL), None)
        if not baseline_row:
            continue
        for c in configs:
            if c["config_label"] == BASELINE_LABEL:
                prescription = ("baseline", "reference point")
            else:
                prescription = classify_prescription(baseline_row, c)
            prescription_results.append({
                **c,
                "baseline_p99_ms": baseline_row["ttft_p99_ms"],
                "baseline_throughput": baseline_row["out_tok_per_s"],
                "p99_delta_pct": ((c["ttft_p99_ms"] - baseline_row["ttft_p99_ms"]) / baseline_row["ttft_p99_ms"] * 100) if baseline_row["ttft_p99_ms"] > 0 else 0,
                "throughput_delta_pct": ((c["out_tok_per_s"] - baseline_row["out_tok_per_s"]) / baseline_row["out_tok_per_s"] * 100) if baseline_row["out_tok_per_s"] > 0 else 0,
                "prescription": prescription[0],
                "prescription_reason": prescription[1],
                "prescription_action": PRESCRIPTION_ACTION.get(prescription[0], ""),
            })
    # Output JSON
    out_json = root / "prescription_map.json"
    with open(out_json, "w") as fp:
        json.dump({
            "tagline": "AXCOB measures where production LLM serving stops being safe, and tells operators what to do next.",
            "corpus_name": root.name,
            "source_label": "measured_by_axcob",
            "baseline_config": BASELINE_LABEL,
            "prescription_categories": list(PRESCRIPTION_ACTION.keys()),
            "results": prescription_results,
        }, fp, indent=2)
    # Output Markdown
    out_md = root / "prescription_report.md"
    PRESC_ICONS = {
        "improvement": "🟢",
        "latency_tradeoff": "🟦",
        "throughput_tradeoff": "🟪",
        "no_change": "⚪",
        "minor_improvement": "🟢",
        "minor_degradation": "🟡",
        "unsafe": "🔴",
        "baseline": "📊",
    }
    with open(out_md, "w") as fp:
        fp.write("# AXCOB Prescription Map -- Round 3.1 Config Sweep\n\n")
        fp.write("> _AXCOB measures where production LLM serving stops being safe, and tells operators what to do next._\n\n")
        fp.write(f"Corpus: `{root.name}`\n")
        fp.write(f"Baseline config: `{BASELINE_LABEL}`\n")
        fp.write(f"Workload: input 8192 + output 256 (ctx8k) on 1×H100 SXM5, Llama 3.1 70B FP8\n\n")
        # Per-concurrency tables
        for conc in sorted(by_conc.keys()):
            fp.write(f"## Concurrency c{conc}\n\n")
            fp.write("| config | P99 TTFT ms | P99 delta | throughput tok/s | thr delta | prescription | action |\n")
            fp.write("|---|---:|---:|---:|---:|---|---|\n")
            for r in [pr for pr in prescription_results if pr["concurrency"] == conc]:
                icon = PRESC_ICONS.get(r["prescription"], "❓")
                fp.write(f"| `{r['config_label']}` | {r['ttft_p99_ms']:.0f} | {r['p99_delta_pct']:+.0f}% | "
                         f"{r['out_tok_per_s']:.1f} | {r['throughput_delta_pct']:+.0f}% | "
                         f"{icon} {r['prescription']} | {r['prescription_action']} |\n")
            fp.write("\n")
        # Summary by prescription type
        fp.write("## Prescription summary across all (config × concurrency) cells\n\n")
        tally = {}
        for r in prescription_results:
            if r["prescription"] != "baseline":
                tally[r["prescription"]] = tally.get(r["prescription"], 0) + 1
        for k in sorted(tally.keys()):
            icon = PRESC_ICONS.get(k, "❓")
            fp.write(f"- {icon} **{k}**: {tally[k]} configs — {PRESCRIPTION_ACTION.get(k, '')}\n")
        fp.write("\n## Verdict legend\n\n")
        for k, action in PRESCRIPTION_ACTION.items():
            icon = PRESC_ICONS.get(k, "❓")
            fp.write(f"- {icon} **{k}** — {action}\n")
        fp.write("\n## Caveats\n\n")
        fp.write("- Each prescription is relative to the baseline config on this hardware and workload only.\n")
        fp.write("- Customer-specific re-measurement is required before applying any prescription in production.\n")
        fp.write("- Throughput trade-offs depend on whether the workload is interactive (SLA-priority) or offline (throughput-priority).\n")
    print(f"Wrote {out_json}")
    print(f"Wrote {out_md}")
    # Console summary
    print(f"\n=== Prescription summary ===")
    for k, count in sorted(tally.items()):
        print(f"  {k:>22}: {count}")

if __name__ == "__main__":
    main()
