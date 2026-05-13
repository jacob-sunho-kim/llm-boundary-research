#!/usr/bin/env bash
# Round 3 config sweep -- Llama 3.1 70B FP8 with VARYING serving configs.
# Goal: produce measured_by_axcob proof that "your vLLM settings are dangerous"
# is a customer-relevant prescription. Each config restart ~60s.
set -uo pipefail   # no -e -- capture OOM as data

source ~/.venv/bin/activate
MODEL="RedHatAI/Meta-Llama-3.1-70B-Instruct-FP8"
BASE_URL="http://localhost:8000"
OUT_DIR="$HOME/axcob_telemetry/round3_llama70b_configsweep_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT_DIR"

wait_ready() {
  local label="$1"
  local start=$(date +%s)
  while true; do
    if curl -sf -m 3 http://localhost:8000/health >/dev/null 2>&1; then
      local elapsed=$(($(date +%s) - start))
      echo "  vLLM ready after ${elapsed}s for config: ${label}"
      return 0
    fi
    if grep -qE "(Traceback|RuntimeError|ValueError|OutOfMemoryError|FAILED)" /tmp/axcob_vllm_r3.log 2>/dev/null; then
      local elapsed=$(($(date +%s) - start))
      echo "  vLLM FAILED after ${elapsed}s for config: ${label}"
      grep -E "(ValueError|RuntimeError|OutOfMemoryError)" /tmp/axcob_vllm_r3.log | tail -3
      echo "OOM_STARTUP ${label}" >> "${OUT_DIR}/oom_events.log"
      return 1
    fi
    local elapsed=$(($(date +%s) - start))
    if [[ $elapsed -gt 300 ]]; then
      echo "  vLLM TIMEOUT for: ${label}"
      return 1
    fi
    sleep 5
  done
}

restart_vllm() {
  local label="$1"
  shift
  local extra_args="$@"
  echo
  echo "### Restart vLLM: ${label} ###"
  tmux kill-session -t axcob_vllm 2>/dev/null
  sleep 3
  rm -f /tmp/axcob_vllm_r3.log
  tmux new-session -d -s axcob_vllm "source ~/.venv/bin/activate && export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True && vllm serve ${MODEL} --tensor-parallel-size 1 --gpu-memory-utilization 0.95 --max-model-len 32768 --kv-cache-dtype fp8 --port 8000 --host 0.0.0.0 ${extra_args} 2>&1 | tee /tmp/axcob_vllm_r3.log"
  sleep 3
  wait_ready "${label}"
  return $?
}

run_bench() {
  local cfg_label="$1" inlen="$2" outlen="$3" conc="$4" prompts="$5"
  local fname="axcob_${cfg_label}_in${inlen}_c${conc}.json"
  echo "  bench: in=${inlen} out=${outlen} conc=${conc} n=${prompts}"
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
    --result-filename "${fname}" \
    > "${OUT_DIR}/${cfg_label}_c${conc}_bench.log" 2>&1
  local rc=$?
  if [[ $rc -ne 0 ]]; then
    echo "    bench EXIT=${rc} (OOM/error)"
    echo "OOM_BENCH ${cfg_label}_c${conc}" >> "${OUT_DIR}/oom_events.log"
  fi
}

# Config sweep -- 6 server configurations
# Each tests how the operator-facing config knob affects production behavior.
# Bench workload kept constant: ctx=8K + out=256, conc {4, 16, 32}

CONFIGS=(
  "baseline|--max-num-seqs 64 --max-num-batched-tokens 8192"
  "seqs16|--max-num-seqs 16 --max-num-batched-tokens 8192"
  "seqs256|--max-num-seqs 256 --max-num-batched-tokens 8192"
  "tokens2048|--max-num-seqs 64 --max-num-batched-tokens 2048"
  "tokens16384|--max-num-seqs 64 --max-num-batched-tokens 16384"
  "no_chunked_prefill|--max-num-seqs 64 --max-num-batched-tokens 8192 --no-enable-chunked-prefill"
)

for cfg in "${CONFIGS[@]}"; do
  label="${cfg%%|*}"
  args="${cfg#*|}"
  
  if restart_vllm "${label}" "${args}"; then
    for conc in 4 16 32; do
      run_bench "${label}" 8192 256 "${conc}" 20
    done
  else
    echo "  Skipping bench for ${label} (startup failed)"
  fi
done

echo
echo "## Round 3 done. Results in: ${OUT_DIR}"
ls -la "${OUT_DIR}/"
echo "--- OOM events ---"
cat "${OUT_DIR}/oom_events.log" 2>/dev/null || echo "(none)"
