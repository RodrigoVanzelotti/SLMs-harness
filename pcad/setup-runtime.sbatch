#!/bin/bash
#SBATCH --job-name=slm-runtime
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=12G
#SBATCH --time=01:00:00
#SBATCH --output=slurm-runtime-%j.log
set -euo pipefail
: "${SLURM_JOB_ID:?Submit with sbatch}"
cd "${SLURM_SUBMIT_DIR:?}"
umask 077
prefix="$HOME/.local/opt/pcad-runtime"
cache="$HOME/.cache/slm-harness/runtime"
mkdir -p "$cache" pcad/results
if [[ ! -x "$cache/bin/micromamba" ]]; then
    curl -fL --retry 3 --max-time 180 https://micro.mamba.pm/api/micromamba/linux-64/latest -o "$cache/micromamba.tar.bz2"
    tar -xjf "$cache/micromamba.tar.bz2" -C "$cache" bin/micromamba
fi
export MAMBA_ROOT_PREFIX="$HOME/.cache/slm-harness/mamba"
"$cache/bin/micromamba" create -y -p "$prefix" --override-channels -c conda-forge python=3.12 nodejs=20 postgresql=16 pip
export PATH="$prefix/bin:$PATH"
npm install -g --prefix "$prefix" pnpm@9.15.9 typescript@5.5.4
python -m pip install -e '.[test]'
cd "$cache"
apt-get download bubblewrap
deb=$(find . -maxdepth 1 -name 'bubblewrap_*.deb' -print -quit)
dpkg-deb -x "$deb" "$cache/bubblewrap"
cp "$cache/bubblewrap/usr/bin/bwrap" "$prefix/bin/bwrap"
cd "$SLURM_SUBMIT_DIR"
export HARNESS_TYPESCRIPT="$prefix/lib/node_modules/typescript"
python -m harness validate -p projects/amazon-mvp > pcad/results/validate.txt
python projects/amazon-mvp/tools/verify_bundle.py todo
python -m pytest -q --tb=short | tee pcad/results/pytest.txt
"$cache/bin/micromamba" list -p "$prefix" --explicit > pcad/results/runtime-explicit.txt
python -m pip freeze > pcad/results/python-requirements.txt
npm ls -g --depth=0 --json > pcad/results/npm-runtime.json
node --version
pnpm --version
postgres --version
bwrap --version
bwrap --ro-bind / / --unshare-user --unshare-pid --proc /proc true
if [[ ! -d "$HOME/dev/amazon-original" ]]; then
    git clone https://github.com/Alles725/amazon "$HOME/dev/amazon-original"
    git -C "$HOME/dev/amazon-original" checkout --detach 44e776b
fi
test "$(git -C "$HOME/dev/amazon-original" rev-parse --short=7 HEAD)" = 44e776b
node projects/amazon-mvp/tools/planner/extract.cjs "$HOME/dev/amazon-original" pcad/results/extract.json
# Offline replay replaces every runner with a no-op; satisfy the declared DB gate only.
DATABASE_URL='postgresql://amazon_mvp@127.0.0.1:1/amazon_mvp?schema=public' python projects/amazon-mvp/tools/verify_bundle.py replay --original "$HOME/dev/amazon-original" --extract pcad/results/extract.json
python projects/amazon-mvp/tools/verify_bundle.py equivalence --original "$HOME/dev/amazon-original"
printf 'Runtime and offline bundle verification complete.\n'
