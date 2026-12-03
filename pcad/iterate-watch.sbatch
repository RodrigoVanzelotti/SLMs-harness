#!/bin/bash
#SBATCH --job-name=amazon-iterate-watch
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:05:00
#SBATCH --output=slurm-amazon-iterate-watch-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
export PATH="$HOME/.local/opt/pcad-runtime/bin:$PATH"
export HARNESS_TYPESCRIPT="$HOME/.local/opt/pcad-runtime/lib/node_modules/typescript"
python pcad/iterate_amazon.py recover "$1" "$2" "$3"
