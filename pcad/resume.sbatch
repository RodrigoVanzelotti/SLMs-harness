#!/bin/bash
#SBATCH --job-name=slm-recovery
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=00:05:00
#SBATCH --output=slurm-recovery-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
export PATH="$HOME/.local/opt/pcad-runtime/bin:$PATH"
export HARNESS_TYPESCRIPT="$HOME/.local/opt/pcad-runtime/lib/node_modules/typescript"
exec python pcad/resume.py "$@"
