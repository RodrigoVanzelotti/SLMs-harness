#!/bin/bash
#SBATCH --job-name=slm-b2-download
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=slurm-b2-download-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
source pcad/ollama-env.sh
export OLLAMA_HOST="127.0.0.1:$((20000 + SLURM_JOB_ID % 30000))"
export CUDA_VISIBLE_DEVICES=""
ollama serve > "pcad/results/b2-download-server-$SLURM_JOB_ID.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true' EXIT
for ((i=0; i<60; i++)); do
    kill -0 "$pid"
    if curl --fail --silent "http://$OLLAMA_HOST/api/version"; then break; fi
    sleep 1
done
ollama pull qwen2.5-coder:14b
curl --fail --silent "http://$OLLAMA_HOST/api/tags" > pcad/results/b2-download-models.json
