#!/usr/bin/env bash
# Round 1 bench runner -- Qwen2.5-32B-Instruct BF16 on H100 SXM5.
# 8 configs covering chat-short + chat-long across 4 concurrency levels.
# Total runtime estimate: 25-40 min.
set -euo pipefail

source ~/.venv/bin/activate

MODEL="Qwen/Qwen2.5-32B-Instruct"
BASE_URL="http://localhost:8000"
OUT_DIR="$HOME/axcob_telemetry/round1_qwen32b_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT_DIR"

run_one() {
  local label="$1" inlen="$2" outlen="$3" conc="$4" prompts="$5"
  echo
  echo "## Bench: ${label} (in=${inlen}, out=${outlen}, conc=${conc}, n=${prompts})"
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
    --result-filename "axcob_${label}_c${conc}.json" \
    2>&1 | tee -a "${OUT_DIR}/run.log"
}

# chat-short: input 128, output 64 -- typical chat workload
for conc in 1 4 16 64; do
  run_one "short" 128 64 "$conc" 100
done

# chat-long: input 2048, output 256 -- RAG / longer context
for conc in 1 4 16 64; do
  run_one "long" 2048 256 "$conc" 50
done

echo
echo "## Round 1 done. Results in: ${OUT_DIR}"
ls -la "${OUT_DIR}/"
