#!/usr/bin/env python3
"""AXCOB Admission Control v0: derive operator policy from boundary_map + cost_model.
Output: concrete cap/route rules an operator can apply to vLLM/SGLang."""
import sys, json, glob
from pathlib import Path

def main():
    if len(sys.argv) != 2:
        print("Usage: generate_admission_control.py <round_dir>")
        sys.exit(1)
    root = Path(sys.argv[1])
    bmap_path = root / "boundary_map.json"
    if not bmap_path.exists():
        print(f"boundary_map.json not found in {root}")
        sys.exit(1)
    bmap = json.loads(bmap_path.read_text())
    configs = bmap["configs"]
    boundaries = bmap.get("detected_boundaries", [])
    
    # Group by workload (input_len + output_len)
    groups = {}
    for c in configs:
        key = (c["input_len"], c["output_len"])
        groups.setdefault(key, []).append(c)
    
    # For each workload, find the highest concurrency that is still 'recommended'
    # And the first concurrency that goes 'unfit' or 'infeasible'
    policies = []
    for key, cfgs in sorted(groups.items()):
        cfgs.sort(key=lambda c: c["concurrency"])
        last_safe = None
        first_unsafe = None
        first_unfit = None
        for c in cfgs:
            if c["verdict"] == "recommended":
                last_safe = c["concurrency"]
            elif c["verdict"] == "degraded" and last_safe is None:
                last_safe = c["concurrency"]  # treat degraded as boundary tolerable
            elif c["verdict"] in ("unfit", "infeasible") and first_unsafe is None:
                first_unsafe = c["concurrency"]
            if c["verdict"] in ("unfit", "infeasible") and first_unfit is None:
                first_unfit = c["concurrency"]
        policies.append({
            "workload": f"input={key[0]} output={key[1]}",
            "input_len": key[0],
            "output_len": key[1],
            "concurrency_cap_for_interactive": last_safe,
            "first_unsafe_concurrency": first_unsafe,
            "policy_actions": [],
        })
    
    # Derive actions per policy
    for p in policies:
        if p["concurrency_cap_for_interactive"] is None:
            p["policy_actions"].append("ROUTE_TO_ASYNC: no interactive zone found for this workload (use async queue)")
            p["policy_actions"].append("EVALUATE_HARDWARE: consider H200 (141GB) or multi-GPU tensor parallel")
            p["policy_actions"].append("EVALUATE_MODEL_ROUTING: try smaller model (Mistral 24B FP8, Llama 8B)")
        else:
            cap = p["concurrency_cap_for_interactive"]
            p["policy_actions"].append(f"SET_CONCURRENCY_CAP_INTERACTIVE: {cap} (per workload {p['workload']})")
            if p["first_unsafe_concurrency"] is not None and p["first_unsafe_concurrency"] / max(cap, 1) <= 4:
                p["policy_actions"].append(f"WARN: unsafe boundary at concurrency {p['first_unsafe_concurrency']} (within 4x of cap)")
            p["policy_actions"].append("ROUTE_OVERFLOW_TO_ASYNC: requests above cap should be queued or rejected")
    
    # Boundary-driven prescriptions
    boundary_prescriptions = []
    for b in boundaries:
        boundary_prescriptions.append({
            "from_conc": b["from_conc"],
            "to_conc": b["to_conc"],
            "workload": b["workload"],
            "rule": f"REJECT or DEFER {b['workload']} requests beyond concurrency={b['from_conc']} — no throughput gain, P99 TTFT explodes {b['ttft_p99_ratio']:.1f}x",
        })
    
    # Output
    out_md = root / "admission_control_recommendations.md"
    out_json = root / "admission_control.json"
    with open(out_json, "w") as fp:
        json.dump({
            "tagline": "AXCOB measures where production LLM serving stops being safe, and tells operators what to do next.",
            "corpus": root.name,
            "policies_per_workload": policies,
            "boundary_prescriptions": boundary_prescriptions,
        }, fp, indent=2)
    
    with open(out_md, "w") as fp:
        fp.write("# AXCOB Admission Control Recommendations\n\n")
        fp.write("> _Concrete cap/route rules an operator can apply to vLLM/SGLang based on the measured boundary map._\n\n")
        fp.write(f"Corpus: `{root.name}`\n\n")
        fp.write("## Per-workload admission policy\n\n")
        fp.write("| workload | concurrency cap (interactive) | first unsafe | policy actions |\n")
        fp.write("|---|---:|---:|---|\n")
        for p in policies:
            cap = p["concurrency_cap_for_interactive"]
            cap_str = str(cap) if cap is not None else "**none — async only**"
            unsafe_str = str(p["first_unsafe_concurrency"]) if p["first_unsafe_concurrency"] else "—"
            actions_str = "<br/>".join(p["policy_actions"])
            fp.write(f"| {p['workload']} | {cap_str} | {unsafe_str} | {actions_str} |\n")
        
        fp.write("\n## Throughput-ceiling rejection rules\n\n")
        if boundary_prescriptions:
            for bp in boundary_prescriptions:
                fp.write(f"- **{bp['workload']}**: {bp['rule']}\n")
        else:
            fp.write("- (no throughput-ceiling boundaries detected)\n")
        
        fp.write("\n## Operator implementation hints (vLLM)\n\n")
        fp.write("- Set `--max-num-seqs <cap>` to the smallest cap across served workloads, OR run multiple vLLM instances per workload class with workload-specific caps.\n")
        fp.write("- Implement at the gateway layer: classify requests by approximate input length, route to the correct vLLM pool.\n")
        fp.write("- Add overflow timeout: reject or queue-with-feedback requests when the active workload is at cap; do not silently degrade.\n")
        fp.write("- Monitor P99 TTFT per workload class; alert when crossing 2s (degraded) or 8s (unfit) thresholds.\n")
        
        fp.write("\n## Caveats\n\n")
        fp.write("- Policy derived from synthetic-benchmark boundaries; customer-workload re-measurement is required before production.\n")
        fp.write("- Caps shown are for **interactive UX SLA** (P99 TTFT < 2s). Offline/batch workloads can use higher caps.\n")
    
    print(f"\n=== Admission Control: {root.name} ===")
    for p in policies:
        cap = p["concurrency_cap_for_interactive"]
        cap_str = f"cap={cap}" if cap else "async-only"
        print(f"  {p['workload']:<35} {cap_str}")
    print(f"\nSaved:")
    print(f"  {out_md}")
    print(f"  {out_json}")

if __name__ == "__main__":
    main()
