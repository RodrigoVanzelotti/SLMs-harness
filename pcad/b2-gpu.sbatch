#!/bin/bash
#SBATCH --job-name=slm-b2-panel
#SBATCH --cpus-per-task=6
#SBATCH --mem=48G
#SBATCH --time=08:00:00
#SBATCH --output=slurm-b2-panel-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
allocation=${1:-1}
mode=${2:-panel}
[[ "$allocation" =~ ^[1-5]$ ]]
[[ "$mode" == panel || "$mode" == full ]]
source pcad/ollama-env.sh
export PATH="$HOME/.local/opt/pcad-runtime/bin:$PATH"
export HARNESS_TYPESCRIPT="$HOME/.local/opt/pcad-runtime/lib/node_modules/typescript"
# The 14B weights are read from shared storage and exceeded Ollama's 5m stall limit.
export OLLAMA_LOAD_TIMEOUT=30m
# PostgreSQL uses 20000..49999 in run.py.
export OLLAMA_HOST="127.0.0.1:$((50000 + SLURM_JOB_ID % 10000))"
scontrol show job "$SLURM_JOB_ID" > "pcad/results/b2-allocation-$SLURM_JOB_ID.txt"
sha256sum pcad/b2*.py pcad/run.py pcad/sandbox.sh pcad/assess.py > "pcad/results/b2-source-$SLURM_JOB_ID.sha256"
sbatch --parsable --partition=shared --dependency="afterany:$SLURM_JOB_ID" pcad/b2-watch.sbatch "$SLURM_JOB_ID" "$allocation" "$SLURM_JOB_PARTITION" "$mode"
ollama serve > "pcad/results/b2-ollama-$SLURM_JOB_ID.log" 2>&1 &
pid=$!
monitor=
trap 'kill "$pid" ${monitor:+"$monitor"} 2>/dev/null || true; wait "$pid" 2>/dev/null || true' EXIT
for ((i=0; i<60; i++)); do
    kill -0 "$pid"
    if curl --fail --silent "http://$OLLAMA_HOST/api/version"; then break; fi
    sleep 1
done
nvidia-smi --query-gpu=timestamp,name,utilization.gpu,memory.used,memory.total,power.draw --format=csv -l 30 > "pcad/results/b2-gpu-$SLURM_JOB_ID.csv" &
monitor=$!
exec_code=0
if [[ "$mode" == full ]]; then
    python pcad/b2-full.py "$allocation" || exec_code=$?
else
    python pcad/b2-matrix.py "$allocation" || exec_code=$?
fi
exit "$exec_code"
