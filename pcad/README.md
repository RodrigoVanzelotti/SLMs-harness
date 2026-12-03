# PCAD execution

The completed r1 failure analysis and the controlled experiments proposed next
are in [amazon-mvp-next-experiments.md](amazon-mvp-next-experiments.md).
The subsequent execution is recorded in [B2-STATUS.md](B2-STATUS.md), including
job IDs and the locations of generated modules. The preserved r1 results are unchanged.

Submit from the repository root on the PCAD, after checking account permissions,
partition limits, and the filesystem used for this checkout:

```bash
id -nG
sinfo -N -p tupi,grace,poti -o '%N %P %T %G'
scontrol show partition
sbatch --parsable --partition=tupi --gres=gpu:1 --cpus-per-task=6 --mem=48G --time=00:30:00 pcad/probe.sbatch
```

Use the partition and resources actually authorized for the account. Record the
returned job ID. The diagnostic does not install packages or start the experiment.
Its log is `slurm-probe-<job-id>.log` in the submission directory.
Connectivity checks report HTTP status codes, including authentication failures;
they do not prove that a complete model or package download will work.

```bash
squeue -u "$USER" -o '%.12i %.10P %.12T %.12M %.12l %R'
scontrol show job JOB_ID
sacct -j JOB_ID --format=JobID,State,ExitCode,Elapsed,MaxRSS,AllocTRES
```

Pending setup: confirm SSH endpoint, authorized resources, persistent storage,
available modules and container isolation before choosing the runtime and preparing
replay, pilot, and bounded experiment resubmission. Keep the original harness
configuration intact and use one persistent run name for each experiment.

For local validation, install the bundle's declared TypeScript version and select
it explicitly (a global TypeScript installation may have an incompatible API):

```bash
npm install --prefix projects/amazon-mvp --ignore-scripts --no-package-lock
export HARNESS_TYPESCRIPT="$PWD/projects/amazon-mvp/node_modules/typescript"
python -m harness validate -p projects/amazon-mvp
```

## Ollama and Qwen

The CPU setup job installs the official Ollama 0.40.16 archive after verifying its
SHA-256, then downloads `qwen2.5-coder:7b` without loading it for inference.
The GPU check runs only if setup succeeds:

```bash
setup_job=$(sbatch --parsable --partition=shared pcad/setup-ollama.sbatch)
sbatch --parsable --partition=tupi --gres=gpu:1 --dependency="afterok:$setup_job" pcad/check-ollama.sbatch
```

Runtime: `~/.local/opt/ollama-0.40.16`; model cache:
`~/.local/share/ollama/models`. Both persist across allocations. No sudo, service
installation, shell-profile changes, or login-node inference are needed.

Inside future GPU jobs, `source pcad/ollama-env.sh` selects this installation and
sets a loopback-only endpoint, context length 32768, and one parallel request.
Start `ollama serve` in the job and stop it on exit. The check jobs override the
port with a job-specific port to avoid collisions; the harness must use the same
endpoint as its server. Do not launch inference on the login node.

The GPU smoke check saves an OpenAI-compatible completion and the server's actual
loaded-model context and GPU memory in `pcad/results/ollama-gpu-check.json`.
It checks that inference succeeds, context equals 32768, and GPU memory is used.
Inspect `ollama ps` and the server log for any partial CPU offload. This check does
not execute the returned code or start the Amazon reconstruction.

## Amazon environment and quality gates

`setup-runtime.sbatch` installs a local conda-forge environment (Python 3.12,
Node 20, PostgreSQL 16), pnpm 9.15.9, TypeScript 5.5.4 and Bubblewrap from the
Debian package. Python 3.12 is needed by the current adapter's `ast.TypeAlias`
reference despite the older documented minimum. Exact conda packages are saved
to `pcad/results/runtime-explicit.txt`. Installation and dependency downloads run
in CPU allocations. The original repository is checked out at `44e776b` only for
offline extraction and equivalence verification.

```bash
setup_job=$(sbatch --parsable --partition=shared pcad/setup-runtime.sbatch)
sbatch --parsable --partition=shared --dependency="afterok:$setup_job" --kill-on-invalid-dep=yes pcad/replay.sbatch
```

`sandbox.sh` exposes only system binaries/libraries, the runtime, harness,
contracts, read-only tests and the selected configuration. It mounts only the
selected run as writable, with a shared dependency cache. User files, SSH keys,
the original checkout and other runs are absent. Replay alone receives the
read-only mock responses. Network access remains available for the local model,
temporary PostgreSQL, package downloads and build requirements.

`run.py` asserts that personal SSH files and the original checkout are hidden,
starts a fresh PostgreSQL database and invokes the harness without changing its
generation logic. Status, text/JSON reports and per-allocation outcomes are saved
alongside the run. The database disappears when the allocation ends.

After replay has passed **all 378 model units and all 44 milestones**, submit:

```bash
sbatch --parsable --partition=tupi --gres=gpu:1 --time=01:00:00 pcad/amazon-mvp.sbatch pilot
```

The pilot automatically submits the full run only after harness exit 0 or 1 and
at least one model unit with declared tests passed. Model failures remain recorded;
preflight, server and interruption errors stop the gate. Do not submit a duplicate full
run. For a deliberate manual continuation, after confirming no job holds this run:

```bash
sbatch --parsable --partition=tupi --gres=gpu:1 pcad/amazon-mvp.sbatch full
```

Pilot and full use the same `pcad-qwen25-7b-r1` run name and preserve the original
model/sampling/regression settings in separate `harness.pcad-*.yaml` files. The
pilot processes at most five units. Full allocations last eight hours; an internal
timer interrupts the harness three minutes before the actual Slurm deadline.
Each full allocation registers a CPU recovery job with an `afterany` dependency,
so recovery also works after a hard Slurm `TIMEOUT`. The controller resumes only
time-limit interruptions with runnable units or ready milestones, at most three
full allocations in total. It archives a stale lock only after verifying its host
and timestamp against the finished job. It never resets escalated model units.
Model failures, cancellations and other failures stop for investigation.

GPU usage is recorded every 30 seconds, along with the Slurm allocation and loaded
model digest/context. GPU inference must stay fully offloaded with context 32768.
The scripts do not supplement model-generated implementations manually.

After generation terminates, `sbatch --partition=shared pcad/assess.sbatch` runs
the existing typecheck and Next.js checks on the partial workspace without model
calls. It asserts that unit states and accepted code remain unchanged. This
assessment is reported separately and never awards milestone or unit success.

Two portability fixes were needed before real replay: copied UTF-8 text compares
CRLF/LF line endings equally (binary files remain strict), and the test runner
resolves Jest's exported `jest/bin/jest` entry point. The template and scaffold
runner are kept identical. Original application implementations and test
assertions were not changed. The planner now treats ambiguous `page.tsx` reads as
milestone dependencies instead of running them against unfinished pages. Orders
tests freeze only `Date` at their existing `NOW` fixture (2026-09-29); their
assertions remain unchanged, and equivalence explicitly checks this documented
test setup adaptation.
Express is publicly linked from the existing lockfile for the isolated Jest
transform's decorator imports; no dependency version or lockfile is changed.
Unit output budgets use the original planner's CRLF convention on every platform,
preserving the original 378 limits exactly.

## Bounded iterative rescue

The full Qwen 14B run left accepted implementations plus escalated roots. To retry
those roots without repeating all accepted work, submit one serial rescue controller:

```bash
sbatch --parsable --partition=tupi --gres=gpu:1 pcad/iterate-amazon.sbatch 1
```

It seeds each new run from accepted code in the previous run and carries the last
failed candidate/error into the next fix prompt. It tries, in order, 14B with 2800
error tokens, 7B with 2800 error tokens, then 14B with higher exploration. Each
configuration is validated before inference. Every round runs unit tests and the
integrated typecheck/build. The controller stops on a complete pass, when no model
or milestone failures remain to retry, or after the three configured strategies.
Allocation timeouts can resume for at most three GPU allocations; model and
infrastructure failures do not trigger blind resubmission. The rounds are a rescue
experiment and must be reported separately from independent full-run benchmarks.

Progress and the cumulative cost ledger are in `pcad/results/iteration/`; the final
workspace is under the final run's `projects/amazon-mvp/runs/<run_name>/workspace/`.

## Visual storefront loop

`visual-amazon.sbatch` is the reduced delivery path. It starts from the best
Qwen 14B checkpoint and processes only the visible catalog, product rail, gallery,
and cart components plus their small dependency closure. Page routing, account,
orders, reviews, payment, and whole-project build failures outside that closure
do not consume model calls or block the visual result.

The controller runs at most two Qwen 14B strategies and two 8-hour allocations.
Progress is in `pcad/results/visual-loop/controller.json`; generated code remains
in `projects/amazon-mvp/runs/pcad-amazon-visual-*/workspace/`.

```bash
sbatch --parsable --partition=tupi --gres=gpu:1 pcad/visual-amazon.sbatch 1
```

The shippable fallback remains `deliverables/amazon-mvp-lite/`. It keeps only
search, catalog, a browser-local cart, and simulated checkout, and therefore does
not depend on the experimental Next.js reconstruction.
