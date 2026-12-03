#!/bin/bash
#SBATCH --job-name=slm-b2-watch
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:05:00
#SBATCH --output=slurm-b2-watch-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
export PATH="$HOME/.local/opt/pcad-runtime/bin:$PATH"
export HARNESS_TYPESCRIPT="$HOME/.local/opt/pcad-runtime/lib/node_modules/typescript"
if [[ "${4:-panel}" == full ]]; then
    python pcad/b2-full.py recover "$1" "$2" "$3"
else
    python pcad/b2-matrix.py recover "$1" "$2" "$3"
fi
