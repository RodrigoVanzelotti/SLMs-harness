#!/bin/bash
#SBATCH --job-name=slm-download
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=slurm-ollama-setup-%j.log

set -euo pipefail
: "${SLURM_JOB_ID:?Submit with sbatch}"
cd "${SLURM_SUBMIT_DIR:?}"
source pcad/ollama-env.sh
umask 077
runtime="$HOME/.local/opt/ollama-0.40.16"
cache="$HOME/.cache/slm-harness"
archive="$cache/ollama-0.40.16-linux-amd64.tar.zst"
digest=87bfafb2acbc89b2e6a1be0a9043de6aa75fb450696f86bc426e65fc448f788d
[[ "$digest" =~ ^[0-9a-f]{64}$ ]]
mkdir -p "$cache" "$HOME/.local/opt" "$OLLAMA_MODELS" pcad/results
hostname
date -u --iso-8601=seconds
command -v zstd
if [[ ! -x "$runtime/bin/ollama" ]]; then
    if ! printf '%s  %s\n' "$digest" "$archive" | sha256sum --check --status; then
        curl --fail --location --retry 3 --connect-timeout 30 --max-time 3000 \
            --continue-at - --output "$archive" \
            https://github.com/ollama/ollama/releases/download/v0.40.16/ollama-linux-amd64.tar.zst
    fi
    printf '%s  %s\n' "$digest" "$archive" | sha256sum --check
    stage=$(mktemp -d "$HOME/.local/opt/.ollama-stage.XXXXXX")
    tar --zstd -xf "$archive" -C "$stage"
    test -x "$stage/bin/ollama"
    mv -T "$stage" "$runtime"
fi
export OLLAMA_HOST="127.0.0.1:$((20000 + SLURM_JOB_ID % 30000))"
export CUDA_VISIBLE_DEVICES=""
export OLLAMA_VULKAN=0
ollama serve > "pcad/results/ollama-download-server-$SLURM_JOB_ID.log" 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true; wait "$server_pid" 2>/dev/null || true' EXIT
ready=0
for ((i=0; i<60; i++)); do
    kill -0 "$server_pid"
    if curl --fail --silent "http://$OLLAMA_HOST/api/version"; then ready=1; break; fi
    sleep 1
done
test "$ready" -eq 1
ollama --version
ollama pull qwen2.5-coder:7b
ollama show qwen2.5-coder:7b
curl --fail --silent --show-error "http://$OLLAMA_HOST/api/tags" > pcad/results/ollama-models.json
python3 - <<'PY'
import json
from pathlib import Path
models = json.loads(Path('pcad/results/ollama-models.json').read_text())['models']
model = next(m for m in models if m['name'] == 'qwen2.5-coder:7b')
assert model['size'] > 0 and model['digest'], model
print(json.dumps(model, indent=2))
PY
printf 'Ollama and Qwen download complete. No inference ran in this CPU job.\n'
