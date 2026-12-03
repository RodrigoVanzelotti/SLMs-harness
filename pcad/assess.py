"""Assess the terminal workspace without model calls or changes to unit outcomes."""
import json
from pathlib import Path
import sys

from harness.orchestrator import Orchestrator


stage, project, config, run_dir = sys.argv[1:]
assert stage == "assess"
run = Path(run_dir)
state = run / "state/status.json"
before = state.read_bytes()
accepted = state.parent / "accepted"
before_code = {p.name: p.read_bytes() for p in accepted.iterdir() if p.is_file()}
assert not Path("/home/users/rpvanzelotti/.ssh").exists()
assert not Path("/home/users/rpvanzelotti/dev/amazon-original").exists()
orch = Orchestrator(Path(project), config_file=config, run_name=run.name)
results = {}
for name in ("typecheck", "storefront-build"):
    tests = [orch.workspace.test_path(f"tests/tools/checks/{name}.check.json")]
    ok, output = orch.checker.run_tests(tests)
    (run / f"assessment-{name}.log").write_text(output + "\n")
    results[name] = {"passed": ok, "log": f"assessment-{name}.log"}
    print(name, "passed" if ok else "failed", flush=True)
assert state.read_bytes() == before, "Integrated assessment changed unit outcomes"
assert before_code == {p.name: p.read_bytes() for p in accepted.iterdir() if p.is_file()}, "Integrated assessment changed accepted code"
(run / "integrated-checks.json").write_text(json.dumps(results, indent=2) + "\n")
with (run / "experiment.md").open("a") as out:
    out.write("\n## Post-run integrated checks\n\n")
    for name, result in results.items():
        out.write(f"- {name}: {'passed' if result['passed'] else 'failed'}; see {result['log']}.\n")
    out.write("\nUnit outcomes were unchanged. This was an assessment, not a model retry.\n")
