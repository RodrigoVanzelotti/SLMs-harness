# Execution record — updated 2026-11-25

## Latest project status

- Full-project continuation job **840435** ran on `tupi4` for **2h01m10s** and
  ended on 2026-11-25. Slurm records `FAILED (exit 1)` because the finite
  controller exhausted its strategies without a complete reconstruction, not
  because of a GPU, environment, or timeout failure. Watcher job **840511**
  completed successfully and correctly did not submit another allocation.
- That checkpoint has **264/378 accepted units, 16 escalated roots, 98 blocked
  dependents, and 10/44 passing milestones**. Whole-project TypeScript and the
  Next.js build still fail, so the complete Amazon MVP is not reconstructed yet.
- Both Qwen 14B continuation strategies completed with richer test-error context,
  five samples and four attempts, but neither accepted an additional unit. The
  final state remains **264 done, 16 escalated, 98 blocked and 10/44 milestones**.
  Across both new rounds there were 640 model calls; 638 candidates failed tests,
  one failed syntax, and no integrated TypeScript or Next.js build passed.
- The continuation controller and Slurm scripts passed six focused local tests,
  Python compilation and shell syntax validation. The synced remote controller
  also passed Python bytecode compilation.
- Visual delivery job **840386** failed safely on `tupi2` before making model
  calls because Ollama loaded Qwen 14B entirely in CPU memory. The controller
  detected zero GPU offload and did not retry or consume inference work.
- The local fallback in `deliverables/amazon-mvp-lite/` now uses the Amazon-like
  navy/orange/yellow palette and keeps only search, catalog, browser-local cart,
  and simulated checkout. It remains runnable without Node, PostgreSQL, or PCAD.
- The Qwen 14B exploratory run and the B2 comparison panel both finished. The
  panel did not promote a configuration; see `pcad/B2-STATUS.md` for results.
- The previous bounded rescue job **840263** exhausted all three configured
  strategies. Its third run is the best checkpoint now used by job 840435.
- Continuation results are recorded under `pcad/results/continuation/`; the
  reconstructed workspace remains under the matching project run directory.

# Execution record — updated 2026-11-19

- SSH: `rpvanzelotti@pcad.inf.ufrgs.br`, existing local `id_ed25519` key.
- Login node: `gppd-hpc`; account: `gppd`; groups include `tupi`, `grace`, `poti`.
- Remote checkout: `/home/users/rpvanzelotti/dev/SLMs-harness` on shared `/home`.
- Source: local commit `b10c604`, transferred as an archive, plus `pcad/` scripts.
  The remote directory has no Git metadata. No commits or pushes were made.
- Probe job: **838449**, `tupi`, one GPU, six CPUs, 48 GiB RAM, 30 minutes.
- Probe finished **COMPLETED, exit 0** on `tupi3`.
- GPU: RTX 4090, 24564 MiB; driver 590.44.01; CUDA compatibility 13.1.
- The compute node has `/usr/local/bin/singularity`; tested npm and PyPI
  connectivity returned HTTP 200. The shared checkout is available there.
- Remote submission record: `pcad/results/probe-submission.txt`.
- Remote diagnostic log: `slurm-probe-838449.log` (created when the job starts).
- All GPU nodes were allocated at submission. Partition time limits: 24 hours.
- Python on login: 3.11.2. Node, pnpm, Ollama, PostgreSQL and container runtimes
  were not found on login PATH; `/etc/profile.d` has no module initialization.
- Unprivileged user namespace smoke check succeeded on login; this does not
  establish compute-node compatibility or provide an experiment sandbox.
- Local bundle inventory: 888 units (267 implement, 111 integrate, 510 provided),
  44 milestones. Description check: zero TODO units.
- Local static validation: zero errors and warnings with explicitly selected
  TypeScript 5.5.4. Global TypeScript 7.0.2 is incompatible with the parser API.
- Local harness suite with TypeScript 5.5.4: **103 passed** in 92.96 seconds.
- Probe script: `bash -n` passed; `git diff --check` passed.

## Ollama setup

- Official Ollama version selected: **0.40.16**; SHA-256:
  `87bfafb2acbc89b2e6a1be0a9043de6aa75fb450696f86bc426e65fc448f788d`.
- Runtime installed without sudo at `~/.local/opt/ollama-0.40.16`.
- Model: `qwen2.5-coder:7b`; persistent cache `~/.local/share/ollama/models`.
- CPU setup job **838468**, partition `shared`: **COMPLETED, exit 0**, in 5m21s
  on `bali2`. Downloaded and verified the model without inference.
- Model installed: 4,683,087,561 bytes, 7.6B parameters, **Q4_K_M**, native
  context length 32768. Manifest digest:
  `dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`.
- GPU validation job **838469**: **COMPLETED, exit 0**, 2m40s, `tupi1`, RTX 4090.
  OpenAI-compatible inference succeeded. Allocated context 32768, 100% GPU,
  loaded model 6,608,251,780 bytes in VRAM.
- Earlier setup job 838466 failed safely before extraction because the script's
  checksum was transcribed incorrectly; corrected against official metadata.
  Its dependent GPU check 838467 was cancelled before execution.
- `pcad/ollama-env.sh` selects the runtime and configures loopback-only serving,
  32768 context tokens, one parallel request and cloud features disabled.
- Setup and GPU validation write logs and JSON artifacts under `pcad/results/`.
  These jobs do not launch the Amazon harness or execute generated code.

## Environment and bundle verification

- Runtime: Python 3.12, Node 20.20.2, pnpm 9.15.9, PostgreSQL 16.16,
  TypeScript 5.5.4, Bubblewrap 0.8.0. No sudo or host service installation.
- PostgreSQL runs inside a restricted namespace with an ephemeral database.
  The namespace hides personal files, SSH credentials, the reference checkout
  and every run except the selected one. Isolation assertions passed in Slurm.
- Original reference: commit `44e776b`. Static replay: all 378 units pass,
  no sanitize repairs. Equivalence: 248 assembled and 502 copied files match,
  allowing CRLF/LF in text and the documented orders fixture-clock adaptation.
- Planner fixes track ambiguous source-page reads as milestone dependencies.
  Orders tests freeze Date at their existing NOW fixture; assertions are unchanged.
- Runner fixes use Jest's exported CLI and expose the already locked Express
  dependency for isolated decorator transpilation. The lockfile is unchanged.
- All 378 original output-token caps are preserved, as are model/sampling settings.
- Local full suite: 122 passed before the final budget regression was added;
  all three planner regressions passed afterward. The remote targeted suite has
  20 passing tests. The initial remote harness suite had 99 passes and four skips
  requiring Node 22.6+ native TypeScript support (not used by Amazon's runners).
- Real replay job **838721**, `shared`: **COMPLETED, exit 0**, 8m45s.
  All **378/378 units and 44/44 milestones passed**, including the eight PostgreSQL
  integration suites, whole-project TypeScript checking and the Next.js build.

## Experiment pipeline

- Pilot job **838723**, `tupi4`: **5/5 units accepted on their first samples**,
  three with declared tests, no escalations. One candidate was sanitized.
- Full run job **838724** finished on `tupi4` in **26m32s**, exit 1:
  **233 accepted, 23 escalated, 122 blocked, zero pending**, 5/44 milestones.
  The full run resumed the five pilot units without rebuilding them.
- CPU recovery watcher **838725** completed successfully and did not resubmit:
  these were model failures, not operational timeouts. No jobs remain active.
- Pilot acceptance requires at least one tested model unit passed and harness
  exit 0 or 1. Model escalations are retained. Infrastructure failures stop it.
- A qualifying pilot submits the full run automatically. Full allocations last
  eight hours and retain the same run name. A timer interrupts three minutes
  before the actual Slurm deadline. An afterany CPU watcher also handles hard
  TIMEOUT, archives only a verified stale lock, and caps the chain at three
  full allocations. It never resets escalated model units.
- Every full allocation records the source manifest, selected configuration,
  Slurm resources, loaded model identity/context and GPU samples every 30 seconds.
- Recovery jobs produce report.json, report.txt, experiment.md and a source-only
  workspace archive. The report separates 378 model units from 510 provided units.
- Source patch, new source files and their SHA-256 manifest are persisted in
  `pcad/results/source.patch`, `source-newfiles.tar`, `source-manifest.json`.
  The full job copied its source manifest and run configuration before generation.
- Post-run assessment job **838826** completed in 2m04s. TypeScript and Next build
  failed on the partial workspace. It asserted that unit states and accepted code
  were unchanged. Some diagnostics concern blocked stubs, others accepted code.
- Of the 233 accepted units, 82 have declared unit tests and 151 do not; acceptance
  does not imply complete correctness. Provided units are excluded from 61.6%.
- Inference: 486 calls, 800303 input tokens, 169393 output tokens, measured by
  Ollama. Maximum observed prompt: 6036 tokens. Full 32k allocation was verified.
- Results, state, attempts, source, logs and resource metadata were downloaded to
  the local checkout. Read `projects/amazon-mvp/runs/pcad-qwen25-7b-r1/relatorio-final.md`.
- The experiment is complete; full reconstruction was not achieved. No manual
  model-code corrections, commits or pushes were made. No TIMEOUT occurred.
