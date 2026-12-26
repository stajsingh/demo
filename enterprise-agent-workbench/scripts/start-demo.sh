#!/bin/bash
set -euo pipefail

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project_dir"

if [ ! -x .venv/bin/python ]; then
  echo 'Create the Python environment using the README setup steps first.'
  exit 1
fi

if curl --silent --fail http://127.0.0.1:8001/api/info 2>/dev/null |
  .venv/bin/python -c 'import json,sys; data=json.load(sys.stdin); sys.exit(0 if data.get("scope") == "Local demo with synthetic profiles and simulated external actions" else 1)' 2>/dev/null; then
  echo 'The agent is already running. Open http://127.0.0.1:8001.'
  exit 0
fi

if command -v ollama >/dev/null 2>&1; then
  ollama_bin="$(command -v ollama)"
elif [ -x ../.local-model/ollama ]; then
  runtime_dir="$(cd ../.local-model && pwd)"
  ollama_bin="$runtime_dir/ollama"
  export OLLAMA_MODELS="$runtime_dir/models"
else
  echo 'Install Ollama from https://ollama.com/download and rerun this command.'
  exit 1
fi

model_pid=''
app_pid=''
cleanup() {
  if [ -n "$app_pid" ]; then kill "$app_pid" 2>/dev/null || true; fi
  if [ -n "$model_pid" ]; then kill "$model_pid" 2>/dev/null || true; fi
}
trap cleanup EXIT INT TERM

if ! curl --silent --fail http://127.0.0.1:11434/api/version >/dev/null; then
  OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 "$ollama_bin" serve &
  model_pid=$!
  for attempt in $(seq 1 30); do
    if curl --silent --fail http://127.0.0.1:11434/api/version >/dev/null; then break; fi
    sleep 1
  done
fi

models=("${DEMO_EMBED_MODEL:-nomic-embed-text}")
if [ "${DEMO_PROVIDER:-ollama}" = "ollama" ]; then models+=("${DEMO_MODEL:-qwen3:1.7b}"); fi
for model in "${models[@]}"; do
  if ! "$ollama_bin" show "$model" >/dev/null 2>&1; then "$ollama_bin" pull "$model"; fi
done
echo 'Open http://127.0.0.1:8001 to use the agent.'
.venv/bin/python -m agentlab.live_demo &
app_pid=$!
wait "$app_pid"
