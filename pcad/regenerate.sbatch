#!/bin/bash
#SBATCH --job-name=slm-regenerate
#SBATCH --cpus-per-task=4
#SBATCH --mem=12G
#SBATCH --time=00:30:00
#SBATCH --output=slurm-regenerate-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
export PATH="$HOME/.local/opt/pcad-runtime/bin:$PATH"
export HARNESS_TYPESCRIPT="$HOME/.local/opt/pcad-runtime/lib/node_modules/typescript"
python -m pytest tests/test_bundle_equivalence.py tests/test_pcad_resume.py tests/test_planner.py -q
node projects/amazon-mvp/tools/planner/extract.cjs "$HOME/dev/amazon-original" pcad/results/extract.json
python projects/amazon-mvp/tools/planner/build_bundle.py "$HOME/dev/amazon-original" pcad/results/extract.json
python -m harness validate -p projects/amazon-mvp > pcad/results/validate.txt
python projects/amazon-mvp/tools/verify_bundle.py todo
DATABASE_URL='postgresql://amazon_mvp@127.0.0.1:1/amazon_mvp?schema=public' python projects/amazon-mvp/tools/verify_bundle.py replay --original "$HOME/dev/amazon-original" --extract pcad/results/extract.json
python projects/amazon-mvp/tools/verify_bundle.py equivalence --original "$HOME/dev/amazon-original"
