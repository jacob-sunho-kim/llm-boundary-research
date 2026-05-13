#!/usr/bin/env bash
# AXCOB Cloud H100 setup -- run inside Lambda instance after SSH.
# Idempotent: safe to re-run.
#
# Usage:
#   curl -L https://raw.githubusercontent.com/<your-handle>/axcob-memoryos/main/scripts/cloud_h100_setup.sh | bash
#   OR
#   scp scripts/cloud_h100_setup.sh ubuntu@<lambda-ip>:~/
#   ssh ubuntu@<lambda-ip> 'bash ~/cloud_h100_setup.sh'

set -euo pipefail

# ----- Constants -----
PYTHON_VERSION="3.12"
VLLM_VERSION=">=0.19"

# ----- Timer start -----
mkdir -p ~/axcob_telemetry
AXCOB_START="$(date -u +%Y%m%dT%H%M%SZ)"
echo "AXCOB_START=${AXCOB_START}" | tee ~/axcob_telemetry/timer.env

echo "## AXCOB H100 setup start: ${AXCOB_START}"
echo

# ----- Section 1: System info -----
echo "## GPU + system info"
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free \
  --format=csv
echo
free -h | head -2
echo
df -h / | head -2
echo

# ----- Section 2: uv + vLLM -----
if ! command -v uv >/dev/null 2>&1; then
  echo "## Installing uv (Python package manager)"
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
# shellcheck disable=SC1091
source "$HOME/.local/bin/env" 2>/dev/null || source "$HOME/.cargo/env" 2>/dev/null || true

if [[ ! -d "$HOME/.venv" ]]; then
  echo "## Creating .venv with Python ${PYTHON_VERSION}"
  uv venv --python "${PYTHON_VERSION}" --seed "$HOME/.venv"
fi
# shellcheck disable=SC1091
source "$HOME/.venv/bin/activate"

if ! python -c "import vllm" 2>/dev/null; then
  echo "## Installing vLLM ${VLLM_VERSION}"
  uv pip install "vllm${VLLM_VERSION}" --torch-backend=auto
else
  echo "## vLLM already installed: $(python -c 'import vllm; print(vllm.__version__)')"
fi

# ----- Section 3: HF token sanity check -----
if [[ -z "${HF_TOKEN:-}" ]]; then
  echo
  echo "!!! HF_TOKEN not set. Export it before running measurements:"
  echo "    export HF_TOKEN=<your_token>"
  echo
fi

# ----- Section 4: GPU telemetry sidecar (start in tmux) -----
TELEM_CSV="$HOME/axcob_telemetry/gpu_telemetry_${AXCOB_START}.csv"
echo "## Starting GPU telemetry sidecar -> ${TELEM_CSV}"

if ! command -v tmux >/dev/null 2>&1; then
  sudo apt-get install -y tmux
fi

tmux kill-session -t axcob_telemetry 2>/dev/null || true
tmux new-session -d -s axcob_telemetry \
  "nvidia-smi \
    --query-gpu=timestamp,utilization.gpu,utilization.memory,memory.used,memory.free,memory.total,temperature.gpu,power.draw \
    --format=csv \
    -lms 1000 \
    > ${TELEM_CSV}"

echo "Telemetry running in tmux session 'axcob_telemetry'."
echo "Attach: tmux attach -t axcob_telemetry"
echo "Stop:   tmux kill-session -t axcob_telemetry"

# ----- Section 5: Show next steps -----
cat <<'EOF'

## Setup complete. Next steps:

  # Activate venv (every new shell)
  source ~/.venv/bin/activate

  # Round 1 (Gemma 4 31B NVFP4, ~2hr, ~$8):
  vllm serve RedHatAI/gemma-4-31B-it-NVFP4 \
    --tensor-parallel-size 1 --gpu-memory-utilization 0.90 \
    --max-model-len 32768 --kv-cache-dtype fp8 \
    --port 8000 --host 0.0.0.0

  # Wait for "Application startup complete", then in another shell:
  vllm bench serve --backend openai \
    --model RedHatAI/gemma-4-31B-it-NVFP4 \
    --base-url http://localhost:8000 \
    --dataset-name random \
    --random-input-len 128 --random-output-len 64 \
    --num-prompts 25 --max-concurrency 1 \
    --save-result --result-dir /tmp/axcob_r1_chat_short

See docs/playbooks/h100_pre_flight_checklist.md for full Round 1/2/3
commands + Round 3 LMCache integration.

EOF

echo "## Setup done at $(date -u +%Y%m%dT%H%M%SZ). Timer started at ${AXCOB_START}."
