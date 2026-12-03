from pathlib import Path
import json
import runpy
import sys
from types import SimpleNamespace

import pytest


resume = runpy.run_path(str(Path(__file__).resolve().parents[1] / "pcad/resume.py"))["should_resume"]


@pytest.mark.parametrize("state,allocation,reason,work,expected", [
    ("TIMEOUT", 1, None, True, True),
    ("FAILED", 2, "time_limit", True, True),
    ("TIMEOUT", 3, None, True, False),
    ("TIMEOUT", 1, None, False, False),
    ("CANCELLED", 1, "time_limit", True, False),
    ("FAILED", 1, "finished_or_interrupted", True, False),
    ("COMPLETED", 1, None, True, False),
])
def test_bounded_operational_recovery(state, allocation, reason, work, expected):
    assert resume(state, allocation, reason, work) is expected


@pytest.mark.parametrize("foreign_lock", [False, True])
def test_timeout_recovers_only_the_finished_jobs_lock(tmp_path, monkeypatch, foreign_lock):
    import harness.spec
    from harness.spec import Unit

    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "pcad/resume.py"))
    project = SimpleNamespace(root=tmp_path / "project", milestones={}, units={
        uid: Unit(uid, "implement", "function", "a.py", uid, f"def {uid}():", "test")
        for uid in ("a", "b")
    })
    monkeypatch.setattr(harness.spec, "load_project", lambda path: project)
    state_dir = project.root / "runs/pcad-qwen25-7b-r1/state"
    state_dir.mkdir(parents=True)
    original = {"units": {"a": {"status": "in_progress"}, "b": {"status": "escalated"}}, "milestones": {}}
    (state_dir / "status.json").write_text(json.dumps(original))
    lock = state_dir / ".lock"
    lock.write_text(json.dumps({"host": "other-node" if foreign_lock else "tupi1", "since": "1970-01-01T00:16:40+00:00"}))
    (tmp_path / "pcad/results").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["resume.py", "123", "1", "tupi"])
    calls = []

    def command(args, **kwargs):
        calls.append(args)
        return "123|TIMEOUT|tupi1|2000|\n" if args[0] == "sacct" else "124\n"

    monkeypatch.setattr(module["subprocess"], "check_output", command)
    if foreign_lock:
        with pytest.raises(AssertionError, match="Lock does not belong"):
            module["main"]()
        assert lock.exists() and len(calls) == 1
    else:
        module["main"]()
        assert not lock.exists() and (state_dir / ".lock-recovered-123").exists()
        assert calls[1][-2:] == ["full", "2"]
    assert json.loads((state_dir / "status.json").read_text()) == original
