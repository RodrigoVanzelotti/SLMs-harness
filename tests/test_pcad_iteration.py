import json
from pathlib import Path
import runpy

import yaml

from harness.state import RunState


def test_seed_run_preserves_accepted_code_and_failed_fix_context(tmp_path: Path, monkeypatch):
    iteration = runpy.run_path(str(Path(__file__).parents[1] / "pcad/iterate_amazon.py"))
    project = tmp_path / "amazon"
    monkeypatch.setitem(iteration, "PROJECT", project)
    source = project / "runs/source"
    state = RunState(source)
    state.dir.mkdir(parents=True)
    state.data["units"] = {
        "kept": {"status": "done", "attempts": 1, "fingerprint": "a", "tests_hash": "b"},
        "retry": {"status": "escalated", "attempts": 3, "rounds": 1,
                  "last_stage": "tests", "last_error": "expected 2, got 1"},
    }
    state.save()
    state.save_accepted("kept", "def kept(): return 1")
    attempt = state.attempts_dir / "retry/r1-implement-a3-s3.md"
    attempt.parent.mkdir(parents=True)
    attempt.write_text("## reply\n\n```python\ndef retry(): return 1\n```\n\n## error\n", encoding="utf-8")
    state.log("candidate", unit="retry", mode="implement", ok=False, rank=8,
              file="attempts/retry/r1-implement-a3-s3.md")

    destination = iteration["seed_run"](source, project / "runs/next")
    seeded = RunState(destination)
    assert seeded.status("kept") == "done"
    assert seeded.load_accepted("kept") == "def kept(): return 1"
    assert seeded.status("retry") == "pending"
    assert seeded.unit("retry")["last_error"] == "expected 2, got 1"
    assert seeded.unit("retry")["last_code"] == "def retry(): return 1"


def test_reconstruction_gate_requires_all_units_milestones_and_integrated_checks():
    helpers = runpy.run_path(str(Path(__file__).parents[1] / "pcad/iterate_amazon.py"))
    gate = helpers["passed"]
    report = {"done": 378, "units_built_by_model": 378, "milestones_passed": 44,
              "milestones_total": 44, "escalated": 0, "blocked": 0, "pending": 0}
    checks = {"typecheck": {"passed": True}, "storefront-build": {"passed": True}}
    assert gate(report, checks)
    checks["storefront-build"]["passed"] = False
    assert not gate(report, checks)


def test_cumulative_metrics_include_baseline_and_each_rescue_round():
    aggregate = runpy.run_path(str(Path(__file__).parents[1] / "pcad/iterate_amazon.py"))["cumulative_metrics"]
    control = {"baseline_metrics": {"llm_calls": 10, "prompt_tokens": 100},
               "rounds": [{"llm_calls": 3, "prompt_tokens": 40}]}
    assert aggregate(control)["llm_calls"] == 13
    assert aggregate(control)["prompt_tokens"] == 140


def test_iteration_recovery_is_finite_and_only_retries_timeouts():
    can_resume = runpy.run_path(str(Path(__file__).parents[1] / "pcad/iterate_amazon.py"))["can_resume"]
    assert can_resume("TIMEOUT", 1, "running", False)
    assert can_resume("FAILED", 2, "running", True)
    assert not can_resume("FAILED", 2, "running", False)
    assert not can_resume("TIMEOUT", 3, "running", False)
    assert not can_resume("TIMEOUT", 1, "complete", False)


def test_visual_loop_limits_work_to_delivery_components_and_their_dependencies():
    helpers = runpy.run_path(str(Path(__file__).parents[1] / "pcad/visual_amazon.py"))
    scope = helpers["visual_scope"]()

    assert set(helpers["TARGETS"]) <= scope
    assert len(scope) < 80
    assert "api.auth.auth.controller.AuthController" not in scope


def test_full_continuation_uses_best_run_and_expanded_fix_budget(tmp_path: Path):
    helpers = runpy.run_path(str(Path(__file__).parents[1] / "pcad/continue_amazon.py"))
    project = tmp_path / "amazon"
    project.mkdir()
    (project / "harness.pcad-qwen14b.yaml").write_text(yaml.safe_dump({
        "run_name": "old",
        "model": {"model": "old", "max_output_tokens": 1, "temperature": 0.2,
                  "exploration_temperature": 0.7},
        "budget": {"max_error_tokens": 700},
        "run": {"samples": 3, "max_attempts": 3},
    }), encoding="utf-8")
    helpers["strategy_config"].__globals__["PROJECT"] = project

    _, run_name, config_name = helpers["strategy_config"](0)
    config = yaml.safe_load((project / config_name).read_text(encoding="utf-8"))
    assert helpers["SOURCE_RUN"] == "pcad-amazon-iterate-r3-qwen14b-explore09"
    assert run_name == "pcad-amazon-continue-r1-qwen14b-deepfix"
    assert config["budget"]["max_error_tokens"] == 4000
    assert config["run"] == {"samples": 5, "max_attempts": 4}
    assert config["model"]["max_output_tokens"] == 4096
