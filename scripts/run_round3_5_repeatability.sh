#!/usr/bin/env bash
# Round 3.5 repeatability check -- re-measures the 2 critical boundary configs
# 3 times each, with vLLM kept in same state, to defend against "noise" critique.
# Run AFTER Round 3.1 completes; uses last vLLM config (baseline).
set -uo pipefail
source ~/.venv/bin/activate

MODEL="RedHatAI/Meta-Llama-3.1-70B-Instruct-FP8"
BASE_URL="http://localhost:8000"
OUT_DIR="$HOME/axcob_telemetry/round3_5_repeatability_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT_DIR"

# Restart vLLM with baseline config (clean state)
tmux kill-session -t axcob_vllm 2>/dev/null
sleep 3
rm -f /tmp/axcob_vllm_r35.log
tmux new-session -d -s axcob_vllm "source ~/.venv/bin/activate && export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True && vllm serve ${MODEL} --tensor-parallel-size 1 --gpu-memory-utilization 0.95 --max-model-len 32768 --kv-cache-dtype fp8 --max-num-seqs 64 --port 8000 --host 0.0.0.0 2>&1 | tee /tmp/axcob_vllm_r35.log"
echo "Waiting for vLLM baseline restart..."
start=$(date +%s)
while true; do
  if curl -sf -m 3 http://localhost:8000/health >/dev/null 2>&1; then
    echo "  vLLM ready after $(($(date +%s) - start))s"
    break
  fi
  if [[ $(($(date +%s) - start)) -gt 300 ]]; then
    echo "  TIMEOUT"
    exit 1
  fi
  sleep 5
done

run_one() {
  local label="$1" inlen="$2" outlen="$3" conc="$4" prompts="$5" trial="$6"
  echo
  echo "## Trial ${trial}: ${label} c=${conc}"
  vllm bench serve \
    --backend openai \
    --model "${MODEL}" \
    --base-url "${BASE_URL}" \
    --dataset-name random \
    --random-input-len "${inlen}" \
    --random-output-len "${outlen}" \
    --num-prompts "${prompts}" \
    --max-concurrency "${conc}" \
    --save-result \
    --result-dir "${OUT_DIR}" \
    --result-filename "axcob_${label}_c${conc}_trial${trial}.json" \
    2>&1 | tee -a "${OUT_DIR}/run.log"
}

# Repeat ctx8k c4 and ctx8k c16 three times each.
# These are the 2 critical boundary points: c4 = last 🟡 degraded, c16 = first 🔴 unfit
for trial in 1 2 3; do
  run_one "ctx8k" 8192 256 4 20 "$trial"
  run_one "ctx8k" 8192 256 16 20 "$trial"
done

echo
echo "## Round 3.5 done. Results in: ${OUT_DIR}"
ls -la "${OUT_DIR}/"

# Quick variance analysis
echo
echo "=== Repeatability analysis ==="
python3 -c "
import json, glob, statistics
from pathlib import Path
import collections

groups = collections.defaultdict(list)
for f in sorted(glob.glob('${OUT_DIR}/axcob_*.json')):
    d = json.loads(Path(f).read_text())
    name = Path(f).stem.replace('axcob_', '').rsplit('_trial', 1)[0]
    groups[name].append(d)

for name, runs in sorted(groups.items()):
    if not runs: continue
    ttft_p99 = [r['p99_ttft_ms'] for r in runs]
    out_thr = [r['output_throughput'] for r in runs]
    if len(ttft_p99) > 1:
        ttft_cov = statistics.stdev(ttft_p99) / statistics.mean(ttft_p99) * 100
        thr_cov = statistics.stdev(out_thr) / statistics.mean(out_thr) * 100
        print(f'  {name}: TTFT_P99 mean={statistics.mean(ttft_p99):.0f}ms COV={ttft_cov:.1f}% | throughput mean={statistics.mean(out_thr):.1f}tok/s COV={thr_cov:.1f}%')
    else:
        print(f'  {name}: only {len(ttft_p99)} run')
"
