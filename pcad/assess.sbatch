#!/bin/bash
#SBATCH --job-name=slm-assessment
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=24G
#SBATCH --time=01:00:00
#SBATCH --output=slurm-assessment-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
sha256sum pcad/assess.py pcad/sandbox.sh > "pcad/results/assessment-source-$SLURM_JOB_ID.sha256"
exec bash pcad/sandbox.sh assess
