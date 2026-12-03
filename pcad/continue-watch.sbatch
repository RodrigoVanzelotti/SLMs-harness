#!/bin/bash
#SBATCH --job-name=amazon-continue-watch
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=00:05:00
#SBATCH --output=slurm-amazon-continue-watch-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
export PATH="$HOME/.local/opt/pcad-runtime/bin:$PATH"
python pcad/continue_amazon.py recover "$1" "$2" "$3"
