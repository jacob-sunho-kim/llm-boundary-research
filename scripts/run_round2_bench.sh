#!/usr/bin/env bash
# Round 2 bench runner -- Llama 3.1 70B FP8 on H100 SXM5.
# Context sweep + OOM boundary search. Captures axcob wedge measured proof.
set -uo pipefail   # NOTE: no -e; we WANT to capture OOM failures as data

source ~/.venv/bin/activate
MODEL="RedHatAI/Meta-Llama-3.1-70B-Instruct-FP8"
BASE_URL="http://localhost:8000"
OUT_DIR="$HOME/axcob_telemetry/round2_llama70b_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT_DIR"

run_one() {
  local label="$1" inlen="$2" outlen="$3" conc="$4" prompts="$5"
  echo
  echo "## Bench: ${label} (in=${inlen}, out=${outlen}, conc=${conc}, n=${prompts})"
  local stamp=$(date -u +%H%M%S)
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
  local rc=$?
  if [[ $rc -ne 0 ]]; then
    echo "## ${label} c=${conc} EXIT=${rc} (likely OOM or server error -- captured as data)"
    echo "OOM_OR_ERROR ${label} conc=${conc}" >> "${OUT_DIR}/oom_events.log"
  fi
}

# Phase 2A: low-context baseline (1K input, output 256)
for conc in 1 4 16 64; do
  run_one "ctx1k" 1024 256 "$conc" 50
done

# Phase 2B: mid-context wedge entry (8K input)
for conc in 1 4 16; do
  run_one "ctx8k" 8192 256 "$conc" 30
done

# Phase 2C: near-OOM (28K input)
for conc in 1 4; do
  run_one "ctx28k" 28672 256 "$conc" 20
done

# Phase 2D: intentional OOM search (28K input, high batch)
for conc in 16 32; do
  run_one "ctx28k_oom" 28672 256 "$conc" 10
done

echo
echo "## Round 2 done. Results in: ${OUT_DIR}"
ls -la "${OUT_DIR}/"
