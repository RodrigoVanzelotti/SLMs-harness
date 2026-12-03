#!/bin/bash
#SBATCH --job-name=slm-probe
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --output=slurm-probe-%j.log

set -euo pipefail
: "${SLURM_JOB_ID:?Submit this script with sbatch}"
: "${SLURM_SUBMIT_DIR:?Missing submission directory}"
cd "$SLURM_SUBMIT_DIR"

date -u --iso-8601=seconds
hostname
id -nG
scontrol show job "$SLURM_JOB_ID"
nvidia-smi
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free --format=csv
free -h
df -h . "${TMPDIR:-/tmp}"
test -r harness/cli.py
test -r projects/amazon-mvp/spec/project.yaml
probe_file=$(mktemp "$SLURM_SUBMIT_DIR/.pcad-probe.XXXXXX")
trap 'rm -f -- "$probe_file"' EXIT
printf 'job=%s node=%s\n' "$SLURM_JOB_ID" "$(hostname)" > "$probe_file"
test -s "$probe_file"

for tool in python3 node pnpm ollama psql initdb apptainer singularity curl; do
    command -v "$tool" || true
done
if type module &>/dev/null; then
    module -t avail 2>&1
fi
if command -v curl >/dev/null; then
    for url in https://registry.npmjs.org/ https://registry.ollama.ai/v2/ https://pypi.org/simple/; do
        printf 'Connectivity: %s\n' "$url"
        curl --connect-timeout 10 --max-time 20 --silent --show-error \
            --output /dev/null --write-out 'HTTP %{http_code}\n' "$url" || true
    done
fi
printf 'Probe complete: %s\n' "$SLURM_JOB_ID"
