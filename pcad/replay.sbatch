#!/bin/bash
#SBATCH --job-name=slm-replay
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=24G
#SBATCH --time=02:00:00
#SBATCH --output=slurm-replay-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
hostname
export PATH="$HOME/.local/opt/pcad-runtime/bin:$PATH"
export HARNESS_TYPESCRIPT="$HOME/.local/opt/pcad-runtime/lib/node_modules/typescript"
python -m harness reset --escalated -p projects/amazon-mvp -c harness.pcad-replay.yaml
exec bash pcad/sandbox.sh replay
