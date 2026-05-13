#!/usr/bin/env python3
"""Corpus analyzer: produces production boundary verdict per measured config.

Verdict rules:
- recommended : baseline meets all SLA (P99 TTFT <= 3000ms, P99 TPOT <= 50ms, no OOM)
- tradeoff    : meets SLA at cost of >20% throughput drop, or >20% TTFT increase
- unsafe      : P99 TTFT 3000-30000ms or P99 TPOT 50-100ms (UX degraded but functional)
- infeasible  : P99 TTFT > 30000ms, or P99 TPOT > 100ms, or OOM

Usage: python analyze_corpus.py <round_dir>
"""
import sys, json, glob, csv
from pathlib import Path

# SLA thresholds -- 4-tier Boundary Map framework
# (reviewer-locked 2026-05-12 final after Round 2 ctx28k_oom analysis)
# - recommended : interactive production OK
# - degraded    : limited use, async/low-SLA OK
# - unfit       : interactive production unfit but functional
# - infeasible  : OOM, timeout, hard failure, scheduler stuck
TTFT_OK = 2000.0            # ms -- P99 < 2s = interactive OK
TTFT_UNFIT = 8000.0         # ms -- P99 > 8s = interactive production unfit
TTFT_INFEASIBLE = 60000.0   # ms -- P99 > 60s = effective timeout / infeasible
TPOT_MEAN_OK = 50.0         # ms per token -- 20 tok/sec per user OK
TPOT_MEAN_DEGRADED = 100.0  # ms per token -- 10 tok/sec marginal (decode broken)
TPOT_P99_BROKEN = 500.0     # ms per token P99 -- severe stalls

# Cross-config boundary detection thresholds
THROUGHPUT_CEILING_DELTA = 0.05  # < 5% throughput gain
TTFT_EXPLOSION_RATIO = 2.0       # > 2x P99 TTFT increase

# Reason code lookup -- machine-readable Boundary Map metadata
REASON_CODES = {
    "p99_ttft_lt_2000ms": "🟢 P99 TTFT < 2s (interactive UX safe)",
    "p99_ttft_2000_8000ms": "🟡 P99 TTFT 2-8s (interactive UX degraded, async OK)",
    "p99_ttft_8000_60000ms": "🔴 P99 TTFT 8-60s (interactive production unfit)",
    "p99_ttft_gt_60000ms": "⚫ P99 TTFT > 60s (effective timeout, infeasible)",
    "tpot_mean_gt_50ms": "decode rate marginal (<20 tok/sec per user)",
    "tpot_mean_gt_100ms": "decode rate too slow (<10 tok/sec per user)",
    "tpot_p99_gt_500ms": "severe inter-token stalls",
    "failed_requests": "request failures observed (OOM/timeout/error)",
    "prefill_latency_collapse": "prefill TTFT dominates response time",
}

# Recommended actions by verdict
RECOMMENDED_ACTIONS = {
    "infeasible": [
        "hard_failure_or_timeout_observed",
        "cap_concurrency_strictly",
        "separate_long_context_queue",
        "evaluate_multi_gpu_or_larger_memory_gpu",
        "evaluate_smaller_model_routing",
        "add_admission_control_with_timeout",
    ],
    "unfit": [
        "interactive_production_unsupported",
        "consider_offline_batch_only",
        "evaluate_multi_gpu_or_larger_memory_gpu",
        "test_serving_config_sweep",
        "evaluate_smaller_model_routing",
    ],
    "degraded": [
        "use_for_async_workflows_only",
        "monitor_p99_ttft",
        "add_admission_control",
        "consider_queue_separation",
    ],
    "recommended": [
        "safe_for_interactive_production",
    ],
}

def assign_verdict(d):
    """4-tier verdict + reason codes per reviewer-locked Boundary Map rules.
    Hierarchy: infeasible > unfit > degraded > recommended."""
    reason_codes = []
    # Hard failure takes priority -- infeasible
    if d.get("failed", 0) > 0:
        return "infeasible", f"failed_requests={d['failed']}", ["failed_requests"], RECOMMENDED_ACTIONS["infeasible"]
    ttft_p99 = d["p99_ttft_ms"]
    tpot_mean = d["mean_tpot_ms"]
    tpot_p99 = d["p99_tpot_ms"]
    # Collect reason codes
    if ttft_p99 > TTFT_INFEASIBLE:
        reason_codes.append("p99_ttft_gt_60000ms")
    elif ttft_p99 > TTFT_UNFIT:
        reason_codes.append("p99_ttft_8000_60000ms")
    elif ttft_p99 > TTFT_OK:
        reason_codes.append("p99_ttft_2000_8000ms")
    else:
        reason_codes.append("p99_ttft_lt_2000ms")
    if tpot_mean > TPOT_MEAN_DEGRADED:
        reason_codes.append("tpot_mean_gt_100ms")
    elif tpot_mean > TPOT_MEAN_OK:
        reason_codes.append("tpot_mean_gt_50ms")
    if tpot_p99 > TPOT_P99_BROKEN:
        reason_codes.append("tpot_p99_gt_500ms")
    # Prefill domination signal
    if tpot_mean > 0 and (d["mean_ttft_ms"] / tpot_mean) > 100:
        reason_codes.append("prefill_latency_collapse")
    # Assign verdict (4-tier hierarchy)
    if ttft_p99 > TTFT_INFEASIBLE or tpot_mean > TPOT_MEAN_DEGRADED or tpot_p99 > TPOT_P99_BROKEN:
        verdict = "infeasible"
    elif ttft_p99 > TTFT_UNFIT:
        verdict = "unfit"
    elif ttft_p99 > TTFT_OK or tpot_mean > TPOT_MEAN_OK:
        verdict = "degraded"
    else:
        verdict = "recommended"
    reason = f"P99_TTFT={ttft_p99:.0f}ms, TPOT_mean={tpot_mean:.1f}ms"
    return verdict, reason, reason_codes, RECOMMENDED_ACTIONS[verdict]

def detect_boundary_transitions(rows):
    """Detect throughput_ceiling_latency_explosion between adjacent concurrency configs.
    Returns list of boundary events."""
    boundaries = []
    # Group by (input_len, output_len) -- same workload, varying concurrency
    groups = {}
    for r in rows:
        key = (r["input_len"], r["output_len"])
        groups.setdefault(key, []).append(r)
    for key, configs in groups.items():
        configs.sort(key=lambda r: r["concurrency"])
        for i in range(len(configs) - 1):
            lo, hi = configs[i], configs[i+1]
            if lo["out_tok_per_s"] <= 0:
                continue
            thr_delta = (hi["out_tok_per_s"] - lo["out_tok_per_s"]) / lo["out_tok_per_s"]
            if lo["ttft_p99_ms"] <= 0:
                continue
            ttft_ratio = hi["ttft_p99_ms"] / lo["ttft_p99_ms"]
            if thr_delta < THROUGHPUT_CEILING_DELTA and ttft_ratio > TTFT_EXPLOSION_RATIO:
                boundaries.append({
                    "boundary_type": "throughput_ceiling_latency_explosion",
                    "workload": f"input={lo['input_len']} output={lo['output_len']}",
                    "from_conc": lo["concurrency"],
                    "to_conc": hi["concurrency"],
                    "throughput_delta_pct": round(thr_delta * 100, 1),
                    "ttft_p99_ratio": round(ttft_ratio, 1),
                    "from_p99_ttft_ms": lo["ttft_p99_ms"],
                    "to_p99_ttft_ms": hi["ttft_p99_ms"],
                    "verdict_sentence": (
                        f"Do not increase concurrency beyond {lo['concurrency']} "
                        f"for input={lo['input_len']} output={lo['output_len']} on this hardware. "
                        f"Going to concurrency={hi['concurrency']} keeps throughput flat "
                        f"({thr_delta*100:+.1f}%) while P99 TTFT explodes {ttft_ratio:.1f}x "
                        f"({lo['ttft_p99_ms']:.0f}ms -> {hi['ttft_p99_ms']:.0f}ms)."
                    ),
                })
    return boundaries

def main():
    if len(sys.argv) != 2:
        print("Usage: analyze_corpus.py <directory>")
        sys.exit(1)
    
    root = Path(sys.argv[1])
    files = sorted(glob.glob(str(root / "axcob_*.json")))
    if not files:
        print(f"No JSON files found in {root}")
        sys.exit(1)
    
    rows = []
    for f in files:
        try:
            d = json.loads(Path(f).read_text())
        except Exception as e:
            print(f"  skip {f}: {e}")
            continue
        label = Path(f).stem.replace("axcob_", "")
        in_tok = d["total_input_tokens"] // max(d["completed"], 1)
        out_tok = d["total_output_tokens"] // max(d["completed"], 1)
        verdict, reason, reason_codes, actions = assign_verdict(d)
        rows.append({
            "label": label,
            "model": d["model_id"],
            "input_len": in_tok,
            "output_len": out_tok,
            "concurrency": d["max_concurrency"],
            "n_prompts": d["completed"],
            "n_failed": d["failed"],
            "req_per_s": round(d["request_throughput"], 2),
            "out_tok_per_s": round(d["output_throughput"], 1),
            "total_tok_per_s": round(d["total_token_throughput"], 1),
            "ttft_mean_ms": round(d["mean_ttft_ms"], 1),
            "ttft_p99_ms": round(d["p99_ttft_ms"], 1),
            "tpot_mean_ms": round(d["mean_tpot_ms"], 2),
            "tpot_p99_ms": round(d["p99_tpot_ms"], 2),
            "duration_s": round(d["duration"], 1),
            "verdict": verdict,
            "verdict_reason": reason,
            "reason_codes": "|".join(reason_codes),
            "recommended_actions": "|".join(actions),
        })
    
    # Sort by input_len ascending, then concurrency ascending
    rows.sort(key=lambda r: (r["input_len"], r["concurrency"]))
    
    # CSV out
    csv_path = root / "summary.csv"
    with open(csv_path, "w") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    
    # Detect cross-config boundary transitions
    boundaries = detect_boundary_transitions(rows)

    # Full JSON output for product pipeline (boundary_map.json)
    json_path = root / "boundary_map.json"
    with open(json_path, "w") as fp:
        json.dump({
            "tagline": "Single-stream tests are not production tests. This measurement framework finds the boundary where LLM serving becomes slow, unstable, or economically inefficient under real concurrency.",
            "corpus_name": root.name,
            "source_label": "measured_by_axcob",
            "tool": "vllm bench serve",
            "configs": rows,
            "detected_boundaries": boundaries,
            "verdict_thresholds": {
                "ttft_p99_recommended_max_ms": TTFT_OK,
                "ttft_p99_unfit_min_ms": TTFT_UNFIT,
                "ttft_p99_infeasible_min_ms": TTFT_INFEASIBLE,
                "tpot_mean_recommended_max_ms": TPOT_MEAN_OK,
                "tpot_mean_degraded_min_ms": TPOT_MEAN_DEGRADED,
                "tpot_p99_broken_min_ms": TPOT_P99_BROKEN,
                "throughput_ceiling_delta_pct": THROUGHPUT_CEILING_DELTA * 100,
                "ttft_explosion_ratio": TTFT_EXPLOSION_RATIO,
            },
        }, fp, indent=2)

    # Markdown table
    md_path = root / "summary.md"
    with open(md_path, "w") as fp:
        fp.write(f"# Boundary Map -- {root.name}\n\n")
        fp.write("> _Single-stream tests are not production tests. "
                 "This measurement framework finds the boundary where LLM serving becomes slow, unstable, "
                 "or economically inefficient under real concurrency._\n\n")
        fp.write(f"Configs analyzed: {len(rows)}\n\n")
        fp.write("## Production boundary verdict per config\n\n")
        fp.write("| label | in | out | conc | n | req/s | out tok/s | TTFT P99 ms | TPOT mean ms | verdict | reason |\n")
        fp.write("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|\n")
        for r in rows:
            verdict_emoji = {"recommended": "🟢", "degraded": "🟡", "unfit": "🔴", "infeasible": "⚫"}.get(r["verdict"], "❓")
            fp.write(f"| {r['label']} | {r['input_len']} | {r['output_len']} | {r['concurrency']} | {r['n_prompts']} | "
                     f"{r['req_per_s']} | {r['out_tok_per_s']} | {r['ttft_p99_ms']:.0f} | {r['tpot_mean_ms']:.1f} | "
                     f"{verdict_emoji} {r['verdict']} | {r['verdict_reason']} |\n")

        fp.write("\n## Verdict legend (4-tier Boundary Map, reviewer-locked)\n\n")
        fp.write(f"- 🟢 **recommended** — P99 TTFT < {TTFT_OK:.0f}ms AND TPOT mean ≤ {TPOT_MEAN_OK:.0f}ms (interactive production OK)\n")
        fp.write(f"- 🟡 **degraded** — P99 TTFT in ({TTFT_OK:.0f}, {TTFT_UNFIT:.0f}]ms or TPOT mean in ({TPOT_MEAN_OK:.0f}, {TPOT_MEAN_DEGRADED:.0f}]ms (limited use, async/low-SLA OK)\n")
        fp.write(f"- 🔴 **unfit** — P99 TTFT in ({TTFT_UNFIT:.0f}, {TTFT_INFEASIBLE:.0f}]ms (interactive production unsupported, offline batch only)\n")
        fp.write(f"- ⚫ **infeasible** — P99 TTFT > {TTFT_INFEASIBLE:.0f}ms or TPOT mean > {TPOT_MEAN_DEGRADED:.0f}ms or P99 TPOT > {TPOT_P99_BROKEN:.0f}ms or OOM/timeout/hard failure\n")

        # Caveats section (reviewer-required)
        fp.write("\n## Caveats (mandatory for external review)\n\n")
        fp.write("- This is a **synthetic benchmark** (vLLM bench serve with `--dataset-name random`). "
                 "Real customer workloads (RAG, code, chat) have different prompt structure, prefix reuse, "
                 "document chunk patterns, and output length distributions. Customer-specific re-measurement is required.\n")
        fp.write("- Results apply to **1× H100 SXM5 under this specific vLLM configuration only**. "
                 "Different provider, vLLM version, CUDA driver, quantization, or engine args may produce different results.\n")
        fp.write("- vLLM's **prefix caching is enabled by default** in this run. Workloads with low prefix reuse "
                 "may show different TTFT than reported here.\n")
        fp.write("- P99 percentiles are computed on the request count shown per config; small sample sizes "
                 "(n<50) can amplify outlier impact.\n")
        fp.write("- Source label: `measured_by_axcob` (raw vLLM bench JSON + GPU telemetry CSV + run.log retained).\n")

        # Boundary transitions section
        if boundaries:
            fp.write("\n## Detected production boundaries (cross-config)\n\n")
            fp.write("The analysis flagged the following throughput-ceiling boundaries — adding concurrency past these points "
                     "increases user latency without raising server throughput. **Cap concurrency at the lower side**:\n\n")
            for b in boundaries:
                fp.write(f"### Boundary: {b['workload']} concurrency {b['from_conc']} → {b['to_conc']}\n\n")
                fp.write(f"- Throughput delta: **{b['throughput_delta_pct']:+.1f}%** (essentially flat)\n")
                fp.write(f"- P99 TTFT explosion: **{b['ttft_p99_ratio']:.1f}×** ({b['from_p99_ttft_ms']:.0f}ms → {b['to_p99_ttft_ms']:.0f}ms)\n")
                fp.write(f"- **Verdict**: {b['verdict_sentence']}\n\n")
        else:
            fp.write("\n## Detected production boundaries (cross-config)\n\n")
            fp.write("(no throughput-ceiling boundaries detected in this corpus)\n\n")
    
    # Console summary
    print(f"\n=== Boundary Map: {root.name} ===")
    print(f"Total configs: {len(rows)}")
    verdicts = {}
    for r in rows:
        verdicts[r["verdict"]] = verdicts.get(r["verdict"], 0) + 1
    for v in ["recommended", "unsafe", "infeasible", "tradeoff"]:
        if v in verdicts:
            print(f"  {v:>12}: {verdicts[v]}")
    print(f"\nSaved:")
    print(f"  {csv_path}")
    print(f"  {md_path}")

    if boundaries:
        print(f"\n=== {len(boundaries)} production boundary transitions detected ===")
        for b in boundaries:
            print(f"  {b['workload']} c{b['from_conc']}->c{b['to_conc']}: throughput {b['throughput_delta_pct']:+.1f}%, TTFT P99 x{b['ttft_p99_ratio']:.1f}")
            print(f"    -> {b['verdict_sentence']}")

    # Generate boundary_insights.md: curated key insight sentences
    insights_path = root / "boundary_insights.md"
    with open(insights_path, "w") as fp:
        fp.write("# Boundary Insights\n\n")
        fp.write("> _Single-stream tests are not production tests. This measurement framework finds the boundary where LLM serving "
                 "becomes slow, unstable, or economically inefficient under real concurrency._\n\n")
        fp.write(f"Corpus: `{root.name}`\n\n")

        # Tally
        verdict_count = {v: sum(1 for r in rows if r["verdict"] == v) for v in ["recommended", "unsafe", "infeasible"]}
        fp.write(f"## Verdict tally ({len(rows)} configs)\n\n")
        fp.write(f"- 🟢 recommended: **{verdict_count.get('recommended', 0)}**\n")
        fp.write(f"- 🟡 unsafe: **{verdict_count.get('unsafe', 0)}**\n")
        fp.write(f"- 🔴 infeasible: **{verdict_count.get('infeasible', 0)}**\n\n")

        # Single-stream baseline
        single_stream = [r for r in rows if r["concurrency"] == 1]
        if single_stream:
            fp.write("## Single-stream illusion\n\n")
            ss_rec = [r for r in single_stream if r["verdict"] == "recommended"]
            fp.write(f"At concurrency 1, **{len(ss_rec)}/{len(single_stream)}** configs look healthy. "
                     "This is the production trap: single-stream tests give false confidence.\n\n")
            for r in single_stream:
                fp.write(f"- `{r['label']}` (input={r['input_len']}, output={r['output_len']}): "
                         f"P99 TTFT {r['ttft_p99_ms']:.0f}ms, throughput {r['out_tok_per_s']:.1f} tok/s — "
                         f"verdict: **{r['verdict']}**\n")
            fp.write("\n")

        # Concurrency collapse per workload
        groups = {}
        for r in rows:
            key = (r["input_len"], r["output_len"])
            groups.setdefault(key, []).append(r)
        fp.write("## Concurrency collapse per workload\n\n")
        for key, configs in sorted(groups.items()):
            configs.sort(key=lambda r: r["concurrency"])
            if len(configs) < 2:
                continue
            lo, hi = configs[0], configs[-1]
            if lo["ttft_p99_ms"] <= 0:
                continue
            ratio = hi["ttft_p99_ms"] / lo["ttft_p99_ms"]
            thr_gain = hi["out_tok_per_s"] / max(lo["out_tok_per_s"], 0.1)
            ideal = hi["concurrency"] / max(lo["concurrency"], 1)
            scaling_eff = (thr_gain / ideal) * 100 if ideal > 0 else 0
            fp.write(f"### input={key[0]} output={key[1]}\n\n")
            fp.write(f"- Concurrency c{lo['concurrency']} → c{hi['concurrency']}: "
                     f"P99 TTFT **{ratio:.1f}×** ({lo['ttft_p99_ms']:.0f}ms → {hi['ttft_p99_ms']:.0f}ms)\n")
            fp.write(f"- Throughput **{thr_gain:.1f}×** ({lo['out_tok_per_s']:.1f} → {hi['out_tok_per_s']:.1f} tok/s); "
                     f"ideal {ideal:.0f}×, actual scaling efficiency **{scaling_eff:.1f}%**\n\n")

        # Detected boundaries (auto sentences)
        if boundaries:
            fp.write("## Throughput-ceiling boundaries (auto-detected)\n\n")
            fp.write("Adding concurrency past these points increases latency without raising server throughput. "
                     "**Cap concurrency at the lower side**:\n\n")
            for b in boundaries:
                fp.write(f"- **{b['workload']}** c{b['from_conc']}→c{b['to_conc']}: "
                         f"throughput {b['throughput_delta_pct']:+.1f}%, P99 TTFT {b['ttft_p99_ratio']:.1f}× — "
                         f"_{b['verdict_sentence']}_\n")
            fp.write("\n")

        # Recommended actions when infeasible configs found
        infeasible = [r for r in rows if r["verdict"] == "infeasible"]
        if infeasible:
            fp.write("## Recommended actions for infeasible configs\n\n")
            seen_actions = set()
            for r in infeasible:
                for a in r["recommended_actions"].split("|"):
                    if a and a not in seen_actions:
                        seen_actions.add(a)
                        fp.write(f"- `{a}`\n")
            fp.write("\n")

    print(f"  {insights_path}")

    print("\nFirst 5 configs:")
    print(f"{'label':<35} {'conc':>5} {'TTFT_P99':>10} {'TPOT_mean':>10} {'verdict':>15}")
    for r in rows[:5]:
        print(f"{r['label']:<35} {r['concurrency']:>5} {r['ttft_p99_ms']:>10.0f} {r['tpot_mean_ms']:>10.2f} {r['verdict']:>15}")

if __name__ == "__main__":
    main()
