#!/bin/bash
set -euo pipefail
: "${SLURM_JOB_ID:?Run inside Slurm}"
stage=${1:?replay, pilot, full, complete, assess, audit, panel or visual}
case "$stage" in replay|pilot|full|complete|assess|audit|panel|visual) ;; *) exit 2;; esac
root=$(cd "$(dirname "$0")/.." && pwd)
project=$(realpath -e "${2:-$root/projects/amazon-mvp}")
[[ "$project" == "$root/"* && -d "$project/spec" ]]
prefix="$HOME/.local/opt/pcad-runtime"
config="harness.pcad-$stage.yaml"
entrypoint="$root/pcad/run.py"
if [[ "$stage" == assess ]]; then
    config=harness.pcad-full.yaml
    entrypoint="$root/pcad/assess.py"
fi
config=${3:-$config}
[[ "$config" != */* && "$config" == *.yaml ]]
run_name=$stage
[[ "$stage" == replay ]] || run_name=pcad-qwen25-7b-r1
[[ "$stage" != replay ]] || run_name=pcad-replay
run_name=${4:-$run_name}
[[ "$run_name" =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]]
units=("${@:5}")
run_dir="$project/runs/$run_name"
mkdir -p "$run_dir" "$root/pcad/cache"
identity="$root/pcad/results/identity-$SLURM_JOB_ID"
mkdir -p "$identity"
printf '%s:x:%s:%s::/tmp/home:/bin/bash\n' "$USER" "$(id -u)" "$(id -g)" > "$identity/passwd"
printf 'members:x:%s:%s\n' "$(id -g)" "$USER" > "$identity/group"
args=(--die-with-parent --new-session --unshare-user --unshare-pid --unshare-ipc --unshare-uts
    --ro-bind /usr /usr --ro-bind /bin /bin --ro-bind /lib /lib --ro-bind /lib64 /lib64
    --proc /proc --dev /dev --tmpfs /tmp --dir /tmp/home --dir /run
    --ro-bind /etc/ssl /etc/ssl --ro-bind /etc/resolv.conf /etc/resolv.conf
    --ro-bind /etc/hosts /etc/hosts --ro-bind /etc/nsswitch.conf /etc/nsswitch.conf
    --ro-bind "$identity/passwd" /etc/passwd --ro-bind "$identity/group" /etc/group
    --ro-bind "$prefix" "$prefix" --ro-bind "$root/harness" "$root/harness"
    --ro-bind "$project/spec" "$project/spec" --ro-bind "$project/tests" "$project/tests"
    --ro-bind "$project/$config" "$project/$config" --bind "$run_dir" "$run_dir"
    --bind "$root/pcad/cache" /cache --ro-bind "$entrypoint" /entrypoint.py
    --clearenv --setenv PATH "$prefix/bin:/usr/bin:/bin" --setenv HOME /tmp/home
    --setenv USER "$USER" --setenv LANG C.UTF-8 --setenv TMPDIR /tmp
    --setenv PYTHONUNBUFFERED 1
    --setenv HARNESS_TYPESCRIPT "$prefix/lib/node_modules/typescript"
    --setenv SLURM_JOB_END_TIME "${SLURM_JOB_END_TIME:?Missing allocation deadline}"
    --setenv SLURM_JOB_ID "$SLURM_JOB_ID" --chdir "$root")
if [[ "$stage" == replay ]]; then
    args+=(--ro-bind "$project/runs/replay-responses.yaml" "$project/runs/replay-responses.yaml")
fi
if [[ "$stage" == audit ]]; then
    args+=(--ro-bind "$project/panel.json" /panel.json)
fi
if [[ "$stage" == complete ]]; then
    args+=(--ro-bind "$root/pcad/assess.py" /assess.py)
fi
exec "$prefix/bin/bwrap" "${args[@]}" "$prefix/bin/python" /entrypoint.py "$stage" "$project" "$config" "$run_dir" "${units[@]}"
