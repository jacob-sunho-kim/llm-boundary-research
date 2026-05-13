#!/usr/bin/env python3
"""AXCOB Policy Generator v2: emits operator-applicable routing rules as JSON.
Reviewer-locked structure: safety_margin, confidence per rule, default route,
full provenance metadata."""
import sys, json, glob, datetime
from pathlib import Path

SAFETY_MARGIN_PCT = 15  # reduce input_tokens_lte by 15% for prompt variance / tokenizer drift

def main():
    if len(sys.argv) < 3:
        print("Usage: generate_policy.py <round_dir> <model_id>")
        sys.exit(1)
    root = Path(sys.argv[1])
    model_id = sys.argv[2]
    bmap_path = root / "boundary_map.json"
    if not bmap_path.exists():
        print(f"boundary_map.json not found in {root}")
        sys.exit(1)
    bmap = json.loads(bmap_path.read_text())
    configs = bmap["configs"]
    groups = {}
    for c in configs:
        key = (c["input_len"], c["output_len"])
        groups.setdefault(key, []).append(c)

    sorted_lens = sorted(groups.keys())
    rules = []
    for i, key in enumerate(sorted_lens):
        cfgs = groups[key]
        cfgs.sort(key=lambda c: c["concurrency"])
        cap_recommended = None
        cap_degraded = None
        for c in cfgs:
            if c["verdict"] == "recommended":
                cap_recommended = c["concurrency"]
            elif c["verdict"] == "degraded":
                if cap_degraded is None:
                    cap_degraded = c["concurrency"]
        input_len = key[0]
        safe_threshold = int(input_len * (100 - SAFETY_MARGIN_PCT) / 100)
        confidence = "high"
        if i > 0:
            prev_len = sorted_lens[i-1][0]
            if input_len / max(prev_len, 1) > 4:
                confidence = "medium"
        rule = {
            "if": {"model": model_id, "input_tokens_lte": safe_threshold},
            "then": {},
            "evidence": {
                "measured_input_len": input_len,
                "measured_output_len": key[1],
                "safety_margin_applied_pct": SAFETY_MARGIN_PCT,
            },
            "confidence": confidence,
        }
        if cap_recommended is not None:
            rule["then"]["max_concurrency_interactive"] = cap_recommended
            rule["then"]["route"] = "interactive"
            if cap_degraded is not None and cap_degraded > cap_recommended:
                rule["then"]["max_concurrency_async"] = cap_degraded
                rule["then"]["async_fallback"] = True
        elif cap_degraded is not None:
            rule["then"]["max_concurrency_async"] = cap_degraded
            rule["then"]["route"] = "async_only"
            rule["then"]["interactive"] = False
            rule["then"]["reason"] = "no recommended config at this input length; only degraded zone observed"
        else:
            rule["then"]["route"] = "reject_or_manual_review"
            rule["then"]["interactive"] = False
            rule["then"]["reason"] = "all configs at this input length are unfit/infeasible -- requires hardware upgrade or model routing"
        rules.append(rule)

    policy = {
        "policy_id": f"axcob_{model_id.replace('/', '_').lower()}_h100_sxm5_20260512_v2",
        "policy_name": f"AXCOB Boundary Policy v2 -- {model_id} on 1x H100 SXM5",
        "policy_version": "v2_with_safety_margin_and_confidence",
        "generated_at": datetime.datetime.utcnow().isoformat() + "Z",
        "source_corpus": str(root),
        "source_label": "measured_by_axcob",
        "tagline": "AXCOB measures where production LLM serving stops being safe, and tells operators what to do next.",
        "model": model_id,
        "engine": "vllm",
        "engine_version": "0.19.1",
        "hardware": "1x_h100_sxm5_80gb",
        "provider": "Spheron_dedicated",
        "workload_type": "synthetic_random",
        "measurement_date": "2026-05-12",
        "safety_margin": {
            "input_token_margin_pct": SAFETY_MARGIN_PCT,
            "reason": "production prompts vary; reserve margin for system prompt, tool calls, tokenizer drift",
        },
        "valid_for": {
            "interactive_sla_p99_ttft_ms_lte": 2000,
            "degraded_sla_p99_ttft_ms_lte": 8000,
            "vllm_version": "0.19.1 or binary-equivalent",
            "single_gpu_only": True,
        },
        "not_valid_for": [
            "different model architecture",
            "different quantization",
            "different GPU (H200, B200, A100, multi-GPU)",
            "multi-GPU tensor parallel deployment",
            "customer production traffic without re-measurement",
            "vLLM major version upgrade",
        ],
        "rules_evaluation_order": "first-match by input_tokens_lte ascending",
        "rules": rules,
        "default": {
            "route": "reject_or_manual_review",
            "interactive": False,
            "reason": "outside_measured_boundary -- input length exceeds largest measured workload",
            "recommended_action": "extend measurement to larger input lengths OR async batch with explicit timeout",
        },
        "caveats": [
            "Synthetic benchmark (vLLM bench serve random) -- customer workload re-measurement required",
            "Concurrency caps apply per vLLM instance; horizontal scaling is separate",
            "Async fallback assumes a separate queue / worker pool exists",
            "Safety margin " + str(SAFETY_MARGIN_PCT) + "% applied to input_tokens thresholds",
            "Round 3.1 config sweep showed vLLM serving knobs do NOT move this boundary -- queue split / multi-GPU / model routing is required",
        ],
        "implementation_hints": {
            "vllm_engine_args": "--max-num-seqs <cap_for_smallest_workload_pool>",
            "gateway_layer": "Classify incoming request input_tokens, select pool, enforce per-pool cap",
            "monitoring": "Alert when measured P99 TTFT crosses 2000ms or 8000ms thresholds",
            "queue_strategy": "Long-context requests should not share queue with short-context at high concurrency",
            "dry_run_mode": "Apply policy in shadow mode for 1 week before enforcement",
        },
    }

    out_path = root / "operator_policy.json"
    with open(out_path, "w") as fp:
        json.dump(policy, fp, indent=2)

    print(f"\n=== Operator Policy v2: {policy['policy_id']} ===")
    for r in rules:
        cond = r["if"]
        action = r["then"]
        conf = r["confidence"]
        print(f"  IF input <= {cond.get('input_tokens_lte', '*')} [confidence={conf}] THEN {json.dumps(action)}")
    print(f"  DEFAULT: {json.dumps(policy['default'])}")
    print(f"\nSaved: {out_path}")

if __name__ == "__main__":
    main()
