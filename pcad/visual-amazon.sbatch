#!/bin/bash
#SBATCH --job-name=amazon-visual
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=48G
#SBATCH --time=08:00:00
#SBATCH --output=slurm-amazon-visual-%j.log
#SBATCH --kill-on-invalid-dep=yes
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
allocation=${1:-1}
[[ "$allocation" =~ ^[1-2]$ ]]
source pcad/ollama-env.sh
export PATH="$HOME/.local/opt/pcad-runtime/bin:$PATH"
export HARNESS_TYPESCRIPT="$HOME/.local/opt/pcad-runtime/lib/node_modules/typescript"
export OLLAMA_LOAD_TIMEOUT=30m
mkdir -p pcad/results/visual-loop
sbatch --parsable --partition=shared --dependency="afterany:$SLURM_JOB_ID" \
  pcad/visual-watch.sbatch "$SLURM_JOB_ID" "$allocation" "$SLURM_JOB_PARTITION" \
  > "pcad/results/visual-loop/watcher-$SLURM_JOB_ID.txt"
hostname > "pcad/results/visual-loop/node-$SLURM_JOB_ID.txt"
scontrol show job "$SLURM_JOB_ID" > "pcad/results/visual-loop/job-$SLURM_JOB_ID.txt"
ollama serve > "pcad/results/visual-loop/ollama-$SLURM_JOB_ID.log" 2>&1 &
server_pid=$!
monitor_pid=
trap 'kill "$server_pid" ${monitor_pid:+"$monitor_pid"} 2>/dev/null || true; wait "$server_pid" 2>/dev/null || true' EXIT
for ((i=0; i<60; i++)); do
  kill -0 "$server_pid"
  curl --fail --silent "http://$OLLAMA_HOST/api/version" && break
  sleep 1
done
curl --fail --silent "http://$OLLAMA_HOST/api/version" >/dev/null
nvidia-smi --query-gpu=timestamp,name,utilization.gpu,memory.used,memory.total,power.draw \
  --format=csv -l 30 > "pcad/results/visual-loop/gpu-$SLURM_JOB_ID.csv" &
monitor_pid=$!
python pcad/visual_amazon.py run "$allocation"
