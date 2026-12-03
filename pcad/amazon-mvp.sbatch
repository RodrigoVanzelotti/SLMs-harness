#!/bin/bash
#SBATCH --job-name=slm-amazon
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=48G
#SBATCH --time=08:00:00
#SBATCH --output=slurm-amazon-%j.log
#SBATCH --kill-on-invalid-dep=yes
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
stage=${1:?pilot or full}
allocation=${2:-1}
[[ "$stage" == pilot || "$stage" == full ]]
[[ "$allocation" =~ ^[1-3]$ ]]
source pcad/ollama-env.sh
export PATH="$HOME/.local/opt/pcad-runtime/bin:$PATH"
export HARNESS_TYPESCRIPT="$HOME/.local/opt/pcad-runtime/lib/node_modules/typescript"
mkdir -p pcad/results
if [[ "$stage" == full ]]; then
    cp pcad/results/source-manifest.json "pcad/results/source-$SLURM_JOB_ID.json"
    sbatch --parsable --partition=shared --dependency="afterany:$SLURM_JOB_ID" pcad/resume.sbatch "$SLURM_JOB_ID" "$allocation" "$SLURM_JOB_PARTITION" | tee "pcad/results/watcher-$SLURM_JOB_ID.txt"
fi
cp "projects/amazon-mvp/harness.pcad-$stage.yaml" "pcad/results/config-$SLURM_JOB_ID.yaml"
hostname
scontrol show job "$SLURM_JOB_ID" > "pcad/results/job-$SLURM_JOB_ID.txt"
ollama serve > "pcad/results/ollama-$SLURM_JOB_ID.log" 2>&1 &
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
base='http://'+os.environ['OLLAMA_HOST']
client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
req=urllib.request.Request(base+'/api/generate',data=json.dumps({
    'model':'qwen2.5-coder:7b','prompt':'','keep_alive':-1,'options':{'num_ctx':32768},'stream':False,
}).encode(),headers={'Content-Type':'application/json'})
with client.open(req,timeout=600) as r: json.load(r)
with client.open(base+'/api/ps',timeout=30) as r: loaded=json.load(r)
m=next(m for m in loaded['models'] if m['name']=='qwen2.5-coder:7b')
assert m['context_length']==32768 and m['size_vram']>=m['size'],m
assert m['digest']=='dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364',m
Path(f"pcad/results/model-{os.environ['SLURM_JOB_ID']}.json").write_text(json.dumps(loaded,indent=2)+'\n')
print('Model loaded on GPU with 32768 context tokens:',m)
PY
nvidia-smi --query-gpu=timestamp,name,utilization.gpu,memory.used,memory.total,power.draw --format=csv -l 30 > "pcad/results/gpu-$SLURM_JOB_ID.csv" &
monitor_pid=$!
set +e
bash pcad/sandbox.sh "$stage"
code=$?
set -e
if [[ "$stage" == pilot && ( "$code" -eq 0 || "$code" -eq 1 ) ]]; then
    python - <<'PY'
import json
from pathlib import Path
from harness.spec import load_project
p=load_project(Path('projects/amazon-mvp').resolve())
run=p.root/'runs/pcad-qwen25-7b-r1'
units=json.loads((run/'state/status.json').read_text())['units']
assert any(u.tests and units[u.id]['status']=='done' for u in p.units.values()), 'No tested model unit passed the pilot'
PY
    printf 'Pilot gate passed; model failures remain recorded and will not be reset.\n'
    sbatch --parsable --partition="$SLURM_JOB_PARTITION" --gres=gpu:1 pcad/amazon-mvp.sbatch full 1 | tee "pcad/results/full-submission-$SLURM_JOB_ID.txt"
fi
exit "$code"
