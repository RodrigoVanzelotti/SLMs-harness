#!/bin/bash
#SBATCH --job-name=amazon-qwen14b
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=48G
#SBATCH --time=08:00:00
#SBATCH --output=slurm-amazon-qwen14b-%j.log
#SBATCH --kill-on-invalid-dep=yes
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"

run_name=pcad-qwen25-14b-full-exploratory-r1
config=harness.pcad-qwen14b.yaml
model=qwen2.5-coder:14b
digest=9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849
run_dir="projects/amazon-mvp/runs/$run_name"
mkdir -p pcad/results "$run_dir"
source pcad/ollama-env.sh
export PATH="$HOME/.local/opt/pcad-runtime/bin:$PATH"
export HARNESS_TYPESCRIPT="$HOME/.local/opt/pcad-runtime/lib/node_modules/typescript"
export OLLAMA_LOAD_TIMEOUT=30m

hostname
scontrol show job "$SLURM_JOB_ID" > "pcad/results/job-qwen14b-$SLURM_JOB_ID.txt"
cp "projects/amazon-mvp/$config" "pcad/results/config-qwen14b-$SLURM_JOB_ID.yaml"
sha256sum "projects/amazon-mvp/$config" pcad/amazon-mvp-qwen14b.sbatch \
  > "pcad/results/source-qwen14b-$SLURM_JOB_ID.sha256"

ollama serve > "pcad/results/ollama-qwen14b-$SLURM_JOB_ID.log" 2>&1 &
server_pid=$!
monitor_pid=
trap 'kill "$server_pid" ${monitor_pid:+"$monitor_pid"} 2>/dev/null || true; wait "$server_pid" 2>/dev/null || true' EXIT
ready=0
for ((i=0; i<60; i++)); do
    kill -0 "$server_pid"
    if curl --fail --silent "http://$OLLAMA_HOST/api/version"; then ready=1; break; fi
    sleep 1
done
test "$ready" -eq 1

python - <<'PY'
import json, os, urllib.request
from pathlib import Path

model = 'qwen2.5-coder:14b'
digest = '9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849'
base = 'http://' + os.environ['OLLAMA_HOST']
client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
headers = {'Content-Type': 'application/json'}
request = urllib.request.Request(
    base + '/api/generate',
    data=json.dumps({'model': model, 'prompt': '', 'keep_alive': -1,
                     'options': {'num_ctx': 32768}, 'stream': False}).encode(),
    headers=headers,
)
with client.open(request, timeout=2400) as response:
    json.load(response)
with client.open(base + '/api/ps', timeout=30) as response:
    loaded = json.load(response)
entry = next(item for item in loaded['models'] if item['name'] == model)
assert entry['digest'] == digest, entry
assert entry['context_length'] == 32768, entry
assert entry['size_vram'] >= entry['size'], entry
Path(f"pcad/results/model-qwen14b-{os.environ['SLURM_JOB_ID']}.json").write_text(
    json.dumps(loaded, indent=2) + '\n', encoding='utf-8')
print('Qwen 14B Q4_K_M verified on GPU with context 32768:', entry, flush=True)
PY

nvidia-smi --query-gpu=timestamp,name,utilization.gpu,memory.used,memory.total,power.draw \
  --format=csv -l 30 > "pcad/results/gpu-qwen14b-$SLURM_JOB_ID.csv" &
monitor_pid=$!
set +e
bash pcad/sandbox.sh complete projects/amazon-mvp "$config" "$run_name"
code=$?
set -e
printf 'Harness/assessment exit code: %s\n' "$code"
exit "$code"
