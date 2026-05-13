#!/usr/bin/env bash
# Round 3.2 workload mix fairness -- FIXED: inline backgrounding, no subshell wait bug.
set -uo pipefail
source ~/.venv/bin/activate

MODEL="RedHatAI/Meta-Llama-3.1-70B-Instruct-FP8"
BASE_URL="http://localhost:8000"
OUT_DIR="$HOME/axcob_telemetry/round3_2_mix_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT_DIR"

bench() {
  local label="$1" inlen="$2" outlen="$3" conc="$4" prompts="$5"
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
    --result-filename "axcob_${label}.json" \
    > "${OUT_DIR}/${label}.log" 2>&1
}

echo
echo "=== Scenario 1: SHORT users ALONE (baseline) ==="
echo "  short ctx=128 c=15 n=200"
bench "scenario1_short_alone" 128 64 15 200
echo "  done."

echo
echo "=== Scenario 2: LONG users ALONE (baseline) ==="
echo "  long ctx=2048 c=5 n=20"
bench "scenario2_long_alone" 2048 256 5 20
echo "  done."

echo
echo "=== Scenario 3: MIX (90% short + 10% long simultaneously) ==="
echo "  short ctx=128 c=15 n=200  +  long ctx=2048 c=5 n=20"
bench "scenario3_mix_short" 128 64 15 200 &
pid_s=$!
bench "scenario3_mix_long" 2048 256 5 20 &
pid_l=$!
wait $pid_s
wait $pid_l
echo "  done."

echo
echo "=== Scenario 4: MIX heavy (50% short + 50% long simultaneously) ==="
echo "  short ctx=128 c=10 n=100  +  long ctx=2048 c=10 n=40"
bench "scenario4_mix_heavy_short" 128 64 10 100 &
pid_s=$!
bench "scenario4_mix_heavy_long" 2048 256 10 40 &
pid_l=$!
wait $pid_s
wait $pid_l
echo "  done."

echo
echo "## Round 3.2 done. Results in: ${OUT_DIR}"
ls -la "${OUT_DIR}/"

echo
echo "=== Fairness analysis ==="
python3 -c "
import json, glob
from pathlib import Path
for f in sorted(glob.glob('${OUT_DIR}/axcob_*.json')):
    d = json.loads(Path(f).read_text())
    label = Path(f).stem.replace('axcob_', '')
    print(f'  {label:<30} P99 TTFT={d[\"p99_ttft_ms\"]:>8.0f}ms  Mean TTFT={d[\"mean_ttft_ms\"]:>8.0f}ms  out_tok/s={d[\"output_throughput\"]:>6.1f}')
"
