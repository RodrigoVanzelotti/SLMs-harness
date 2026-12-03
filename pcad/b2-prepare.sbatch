#!/bin/bash
#SBATCH --job-name=slm-b2-quality
#SBATCH --cpus-per-task=6
#SBATCH --mem=24G
#SBATCH --time=02:00:00
#SBATCH --output=slurm-b2-quality-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
export PATH="$HOME/.local/opt/pcad-runtime/bin:$PATH"
export HARNESS_TYPESCRIPT="$HOME/.local/opt/pcad-runtime/lib/node_modules/typescript"
python -m pytest tests/test_bundle_equivalence.py tests/test_pcad_resume.py tests/test_planner.py tests/test_pcad_b2.py -q
if [[ ! -f pcad/results/b2/manifest.json ]]; then
    python pcad/b2.py prepare
fi
project="$PWD/pcad/results/b2/project"
python -m harness validate -p "$project" -c golden.yaml
python -m harness validate -p "$project" -c e1.yaml
python -m harness validate -p "$PWD/pcad/results/b2/project-e3" -c e3.yaml
python "$project/tools/verify_bundle.py" todo
DATABASE_URL='postgresql://amazon_mvp@127.0.0.1:1/amazon_mvp?schema=public' python "$project/tools/verify_bundle.py" replay --original "$HOME/dev/amazon-original" --extract pcad/results/extract.json
python "$project/tools/verify_bundle.py" equivalence --original "$HOME/dev/amazon-original"
bash pcad/sandbox.sh replay "$project" golden.yaml b2-golden
python - <<'PY'
import json
from pathlib import Path
p = Path('pcad/results/b2/project/runs/b2-golden/report.json')
r = json.loads(p.read_text())
assert r['done'] == 378 and r['milestones_passed'] == 44, r
PY
if [[ ! -f "$project/runs/b2-audit/state/status.json" ]]; then
    python pcad/b2.py snapshot b2-audit r1
fi
bash pcad/sandbox.sh audit "$project" e0.yaml b2-audit
python - <<'PY'
import json
from pathlib import Path
r = json.loads(Path('pcad/results/b2/project/runs/b2-audit/dependency-audit.json').read_text())
assert r['sf.features.home.catalog-mock.varied']['result'] == 'failed', r
print('New varied test passes the original and rejects the accepted r1 defect.')
PY
