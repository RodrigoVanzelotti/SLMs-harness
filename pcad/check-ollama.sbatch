#!/bin/bash
#SBATCH --job-name=slm-qwen-check
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=48G
#SBATCH --time=00:20:00
#SBATCH --output=slurm-ollama-check-%j.log

set -euo pipefail
: "${SLURM_JOB_ID:?Submit with sbatch and one GPU}"
cd "${SLURM_SUBMIT_DIR:?}"
source pcad/ollama-env.sh
umask 077
mkdir -p pcad/results
hostname
date -u --iso-8601=seconds
scontrol show job "$SLURM_JOB_ID"
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free --format=csv
export OLLAMA_HOST="127.0.0.1:$((20000 + SLURM_JOB_ID % 30000))"
ollama serve > "pcad/results/ollama-gpu-server-$SLURM_JOB_ID.log" 2>&1 &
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
python3 - <<'PY'
import json
import os
from pathlib import Path
import urllib.request

base = 'http://' + os.environ['OLLAMA_HOST']
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
body = {
    'model': 'qwen2.5-coder:7b',
    'messages': [{'role': 'user', 'content': 'Write only a TypeScript function add(a: number, b: number): number that returns their sum.'}],
    'temperature': 0.2, 'max_tokens': 128, 'stream': False,
}
request = urllib.request.Request(base + '/v1/chat/completions',
    data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
with opener.open(request, timeout=600) as response:
    completion = json.load(response)
assert completion['choices'][0]['message']['content'].strip(), completion
with opener.open(base + '/api/ps', timeout=30) as response:
    loaded = json.load(response)
model = next(m for m in loaded['models'] if m['name'] == 'qwen2.5-coder:7b')
assert model['context_length'] == 32768, model
assert model['size_vram'] > 0, model
artifact = {'job_id': os.environ['SLURM_JOB_ID'], 'completion': completion, 'loaded': loaded}
Path('pcad/results/ollama-gpu-check.json').write_text(json.dumps(artifact, indent=2) + '\n')
print(json.dumps(artifact, indent=2))
PY
ollama ps
nvidia-smi
printf 'GPU inference and 32768-token allocated context verified.\n'
