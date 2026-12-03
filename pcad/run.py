"""Run the unchanged harness with a disposable database inside the restricted mount namespace."""
import contextlib
import hashlib
import json
import os
import runpy
from pathlib import Path
import signal
import subprocess
import sys
import time

from harness.cli import main

stage, project, config, run_dir, *units = sys.argv[1:]
run_dir = Path(run_dir)
assert stage in {"replay", "pilot", "full", "complete", "audit", "panel", "visual"}
assert not Path("/home/users/rpvanzelotti/.ssh").exists(), "Personal SSH files are exposed"
assert not Path("/home/users/rpvanzelotti/dev/amazon-original").exists(), "Original source is exposed"
assert not os.environ.get("SSH_AUTH_SOCK"), "SSH agent is exposed"
if stage != "replay":
    assert not (Path(project) / "runs/replay-responses.yaml").exists(), "Original replies are exposed"
print("Isolation checks passed: personal files and original source are hidden.", flush=True)
db = Path("/tmp/pg16")
port = 20000 + int(os.environ["SLURM_JOB_ID"]) % 30000
started = time.monotonic()
timed_out = False


def interrupt(signum, frame):
    global timed_out
    timed_out = signum == signal.SIGALRM
    raise KeyboardInterrupt


signal.signal(signal.SIGINT, interrupt)
signal.signal(signal.SIGTERM, interrupt)
signal.signal(signal.SIGALRM, interrupt)
subprocess.run(["initdb", "-D", str(db), "-A", "trust", "-U", "amazon_mvp", "--no-locale", "-E", "UTF8"], check=True)
subprocess.run(["pg_ctl", "-D", str(db), "-l", "/tmp/postgres.log", "-o", f"-h 127.0.0.1 -p {port} -k /tmp", "-w", "start"], check=True)
code = 2
try:
    subprocess.run(["createdb", "-h", "127.0.0.1", "-p", str(port), "-U", "amazon_mvp", "amazon_mvp"], check=True)
    os.environ["DATABASE_URL"] = f"postgresql://amazon_mvp@127.0.0.1:{port}/amazon_mvp?schema=public"
    args = ["-p", project, "-c", config, "-r", run_dir.name]
    # End before Slurm kills the allocation, including during a slow model request.
    signal.alarm(max(1, int(int(os.environ["SLURM_JOB_END_TIME"]) - time.time() - 180)))
    try:
        if stage in {"audit", "panel", "visual"}:
            from harness.orchestrator import Orchestrator
            orch = Orchestrator(Path(project), config_file=config, run_name=run_dir.name)
            # Diagnostics must not repair unrelated units through milestones.
            orch.project.milestones = {}
            if stage == "visual":
                assert units
                orch.project.milestones = {}
                code = orch.run(only=units, with_dependencies=True)
            elif stage == "panel":
                assert len(units) == 1
                code = orch.run(only=units)
            else:
                orch.require_valid()
                with orch.state.lock():
                    frozen = {uid: orch.state.load_accepted(uid) for uid, entry in orch.state.data['units'].items()
                              if entry['status'] == 'done'}
                    orch.sync()
                    # New test fingerprints can invalidate r1; audit its actual code, not replacement stubs.
                    for uid, source in frozen.items():
                        assert source is not None
                        orch.workspace.write_region(orch.project.units[uid], source)
                    orch.require_importable()
                    targets = json.loads(Path('/panel.json').read_text())
                    dependencies = {d for uid in targets for d in orch.project.units[uid].deps}
                    dependencies.add('sf.features.home.catalog-mock.varied')
                    results = {}
                    for uid in sorted(dependencies):
                        unit = orch.project.units[uid]
                        if unit.type == 'provided':
                            continue
                        if not unit.tests:
                            results[uid] = {'result': 'untested'}
                            continue
                        tests = [orch.workspace.test_path(t) for t in unit.tests]
                        orch.workspace.restore_tests(tests)
                        ok, output = orch.checker.run_tests(tests)
                        (run_dir / f'audit-{uid}.log').write_text(output, encoding='utf-8')
                        results[uid] = {'result': 'passed' if ok else 'failed',
                                        'source_sha256': hashlib.sha256(frozen[uid].encode()).hexdigest()}
                    (run_dir / 'dependency-audit.json').write_text(json.dumps(results, indent=2) + '\n')
                code = 0
        else:
            code = main(["run", *args, *(["--max-units", "5"] if stage == "pilot" else [])])
    except KeyboardInterrupt:
        code = 130
    finally:
        signal.alarm(0)
    for command, filename in ((["status"], "status.txt"), (["report"], "report.txt"), (["report", "--json"], "report.json")):
        with (run_dir / filename).open("w") as out, contextlib.redirect_stdout(out):
            main([*command, *args])
    if stage == 'complete' and code in (0, 1):
        # Assess with the same disposable database and keep all generated code unchanged.
        previous_args = sys.argv
        try:
            sys.argv = ['/assess.py', 'assess', project, config, str(run_dir)]
            runpy.run_path('/assess.py', run_name='__main__')
        finally:
            sys.argv = previous_args
finally:
    signal.alarm(0)
    subprocess.run(["pg_ctl", "-D", str(db), "-m", "fast", "-w", "stop"], check=False)
    (run_dir / f"allocation-{os.environ['SLURM_JOB_ID']}.json").write_text(json.dumps({
        "stage": stage, "job": os.environ["SLURM_JOB_ID"], "exit_code": code,
        "reason": "time_limit" if timed_out else "finished_or_interrupted",
        "elapsed_s": round(time.monotonic() - started, 2),
    }, indent=2) + "\n")
sys.exit(code)
