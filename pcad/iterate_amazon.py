"""Bounded SLM rescue rounds that preserve accepted work and failure context."""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

import yaml
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from harness.state import RunState

PROJECT = ROOT / "projects/amazon-mvp"
RESULTS = ROOT / "pcad/results/iteration"
CONTROL = RESULTS / "controller.json"
SOURCE_RUN = "pcad-qwen25-14b-full-exploratory-r1"
MAX_ALLOCATIONS = 3
STRATEGIES = (
    ("qwen14b-error2800", "harness.pcad-qwen14b.yaml", "qwen2.5-coder:14b", 0.7),
    ("qwen7b-error2800", "harness.pcad-full.yaml", "qwen2.5-coder:7b", 0.7),
    ("qwen14b-explore09", "harness.pcad-qwen14b.yaml", "qwen2.5-coder:14b", 0.9),
)


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def passed(report: dict, checks: dict) -> bool:
    return (report["done"] == report["units_built_by_model"]
            and report["milestones_passed"] == report["milestones_total"]
            and report["escalated"] == report["blocked"] == report["pending"] == 0
            and set(checks) == {"typecheck", "storefront-build"}
            and all(item["passed"] for item in checks.values()))


def failed_code(source: Path, uid: str, entry: dict) -> str | None:
    if entry.get("last_code"):
        return entry["last_code"]
    prefix = f"attempts/{uid}/r{entry.get('rounds', 1)}-implement-"
    candidates = [event for event in RunState(source).events()
                  if event.get("event") == "candidate" and event.get("unit") == uid
                  and event.get("mode") == "implement" and not event.get("ok")
                  and event.get("file", "").startswith(prefix)]
    if not candidates:
        return None
    best = max(enumerate(candidates), key=lambda item: (item[1].get("rank", 0), item[0]))[1]
    attempt = source / "state" / best["file"]
    if not attempt.is_file():
        return None
    text = attempt.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"(?ms)^## reply\s*\n(.*?)(?=^## (?:sanitize|notes|error)\s*$|\Z)", text)
    if not match:
        return None
    from harness.text import extract_code
    return extract_code(match.group(1))


def seed_run(source: Path, destination: Path) -> Path:
    from harness.state import RunState
    from pcad.b2 import seed_state

    if destination.exists():
        return destination
    seed_state(source, destination)
    source_data = json.loads((source / "state/status.json").read_text(encoding="utf-8"))
    seeded = RunState(destination)
    with seeded.lock():
        for uid, old in source_data["units"].items():
            if old.get("status") != "escalated":
                continue
            seeded.data["units"][uid] = {
                "status": "pending", "attempts": 0, "rounds": old.get("rounds", 0),
                "last_stage": old.get("last_stage", "unknown"),
                "last_error": old.get("last_error", ""),
                "last_code": failed_code(source, uid, old),
            }
        seeded.save()
        seeded.log("iteration_seed", source_run=source.name,
                   retried=[uid for uid, old in source_data["units"].items()
                            if old.get("status") == "escalated"])
    return destination


def strategy_config(index: int) -> tuple[str, str, str]:
    name, base, model, exploration = STRATEGIES[index]
    run_name = f"pcad-amazon-iterate-r{index + 1}-{name}"
    config = yaml.safe_load((PROJECT / base).read_text(encoding="utf-8"))
    config["run_name"] = run_name
    config["model"]["model"] = model
    config["model"]["exploration_temperature"] = exploration
    config["budget"]["max_error_tokens"] = 2800
    config_path = f"harness.pcad-iteration-{index + 1}.yaml"
    (PROJECT / config_path).write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return name, run_name, config_path


def _new_control(allocation: int) -> dict:
    source_report = json.loads((PROJECT / "runs" / SOURCE_RUN / "report.json").read_text(encoding="utf-8"))
    metrics = ("llm_calls", "prompt_tokens", "completion_tokens", "llm_seconds", "wall_seconds")
    return {"phase": "running", "strategy_index": 0, "source_run": SOURCE_RUN,
            "baseline_metrics": {key: source_report.get(key, 0) for key in metrics},
            "allocation": allocation, "rounds": [], "planned_timeout": False}


def cumulative_metrics(control: dict) -> dict:
    keys = ("llm_calls", "prompt_tokens", "completion_tokens", "llm_seconds", "wall_seconds")
    runs = [control["baseline_metrics"], *control["rounds"]]
    return {key: round(sum(run.get(key, 0) for run in runs), 1) for key in keys}


def can_resume(state: str, allocation: int, phase: str, planned_timeout: bool) -> bool:
    return allocation < MAX_ALLOCATIONS and phase == "running" and (
        state == "TIMEOUT" or (state == "FAILED" and planned_timeout)
    )


def run_iterations(allocation: int) -> int:
    RESULTS.mkdir(parents=True, exist_ok=True)
    control = json.loads(CONTROL.read_text(encoding="utf-8")) if CONTROL.exists() else _new_control(allocation)
    assert control["phase"] == "running", f"Iteration controller is {control['phase']}; refusing a duplicate run."
    control.update(allocation=allocation, job=os.environ["SLURM_JOB_ID"], planned_timeout=False)
    write_json(CONTROL, control)
    matrix = runpy.run_path(str(ROOT / "pcad/b2-matrix.py"))

    if not control.get("preflight_complete"):
        validation = {}
        for index, options in enumerate(STRATEGIES):
            strategy = options[0]
            _, _, config = strategy_config(index)
            log = RESULTS / f"validate-{index + 1}.log"
            with log.open("w", encoding="utf-8") as output:
                result = subprocess.run([sys.executable, "-m", "harness", "validate", "-p", str(PROJECT),
                                         "-c", config], cwd=ROOT, stdout=output, stderr=subprocess.STDOUT)
            validation[strategy] = {"exit_code": result.returncode, "log": str(log.relative_to(ROOT))}
            if result.returncode:
                control.update(phase="validation_failure", validation=validation)
                write_json(CONTROL, control)
                return 2
        control.update(preflight_complete=True, validation=validation)
        write_json(CONTROL, control)

    while control["strategy_index"] < len(STRATEGIES):
        index = control["strategy_index"]
        strategy, run_name, config = strategy_config(index)
        run_dir = PROJECT / "runs" / run_name
        if not run_dir.exists():
            seed_run(PROJECT / "runs" / control["source_run"], run_dir)
        control.update(active_run=run_name, active_strategy=strategy)
        write_json(CONTROL, control)

        model = STRATEGIES[index][2]
        matrix["load_model"](model)
        log = RESULTS / f"{run_name}-job-{os.environ['SLURM_JOB_ID']}.log"
        with log.open("w", encoding="utf-8") as output:
            result = subprocess.run(["bash", "pcad/sandbox.sh", "complete", str(PROJECT), config, run_name],
                                    cwd=ROOT, stdout=output, stderr=subprocess.STDOUT)
        if result.returncode == 130:
            control.update(planned_timeout=True, last_exit="time_limit")
            write_json(CONTROL, control)
            return 75
        if result.returncode not in (0, 1):
            control.update(phase="infrastructure_failure", last_exit=result.returncode)
            write_json(CONTROL, control)
            return result.returncode

        report_path, checks_path = run_dir / "report.json", run_dir / "integrated-checks.json"
        if not report_path.is_file() or not checks_path.is_file():
            control.update(phase="infrastructure_failure", last_exit="missing_reports")
            write_json(CONTROL, control)
            return 2
        report = json.loads(report_path.read_text(encoding="utf-8"))
        checks = json.loads(checks_path.read_text(encoding="utf-8"))
        full = passed(report, checks)
        status = json.loads((run_dir / "state/status.json").read_text(encoding="utf-8"))
        escalated = sorted(uid for uid, entry in status["units"].items() if entry.get("status") == "escalated")
        control["rounds"].append({"strategy": strategy, "run": run_name, "model": model,
                                  "config_sha256": hashlib.sha256((PROJECT / config).read_bytes()).hexdigest(),
                                  "model_manifest": f"pcad/results/model-{os.environ['SLURM_JOB_ID']}-{model.split(':')[-1]}.json",
                                  "done": report["done"], "escalated": report["escalated"],
                                  "blocked": report["blocked"], "pending": report["pending"],
                                  "milestones": f"{report['milestones_passed']}/{report['milestones_total']}",
                                  **{key: report.get(key, 0) for key in
                                     ("llm_calls", "prompt_tokens", "completion_tokens", "llm_seconds", "wall_seconds")},
                                  "integrated_checks": checks, "log": str(log.relative_to(ROOT))})
        control.update(source_run=run_name, active_run=None, active_strategy=None)
        if full:
            control["phase"] = "complete"
            write_json(CONTROL, control)
            write_json(RESULTS / "final-report.json", {"complete": True, "rounds": control["rounds"],
                                                        "final_run": run_name, "report": report,
                                                        "integrated_checks": checks,
                                                        "cumulative_metrics": cumulative_metrics(control)})
            return 0
        escalated_milestones = any(entry.get("status") == "escalated"
                                   for entry in status.get("milestones", {}).values())
        if not escalated and not escalated_milestones:
            control["phase"] = "incomplete"
            control["reason"] = "No escalated units remain to retry; inspect integrated checks and report."
            write_json(CONTROL, control)
            write_json(RESULTS / "final-report.json", {"complete": False, "rounds": control["rounds"],
                                                        "final_run": run_name, "report": report,
                                                        "integrated_checks": checks, "reason": control["reason"],
                                                        "cumulative_metrics": cumulative_metrics(control)})
            return 1
        control["strategy_index"] += 1
        write_json(CONTROL, control)

    control["phase"] = "exhausted"
    control["reason"] = "All bounded model strategies were used without full reconstruction."
    write_json(CONTROL, control)
    final_run = control["source_run"]
    final_dir = PROJECT / "runs" / final_run
    report = json.loads((final_dir / "report.json").read_text(encoding="utf-8"))
    checks = json.loads((final_dir / "integrated-checks.json").read_text(encoding="utf-8"))
    write_json(RESULTS / "final-report.json", {"complete": False, "rounds": control["rounds"],
                                                "final_run": final_run, "report": report,
                                                "integrated_checks": checks, "reason": control["reason"],
                                                "cumulative_metrics": cumulative_metrics(control)})
    return 1


def recover(parent: str, allocation: int, partition: str) -> None:
    assert parent.isdigit() and partition in {"tupi", "grace", "poti"}
    rows = subprocess.check_output(["sacct", "-X", "-n", "-P", "-j", parent,
                                   "--format=JobIDRaw,State,NodeList,End"], text=True,
                                  env={**os.environ, "SLURM_TIME_FORMAT": "%s"}).splitlines()
    row = next(parts for line in rows if (parts := line.split("|"))[0] == parent)
    state, node, ended = row[1:4]
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    retry = (control.get("job") == parent
             and can_resume(state.split()[0], allocation, control["phase"], control.get("planned_timeout", False)))
    next_job = None
    if retry:
        run_name = control.get("active_run")
        lock = PROJECT / "runs" / run_name / "state/.lock" if run_name else None
        if lock and lock.exists():
            holder = json.loads(lock.read_text(encoding="utf-8"))
            assert holder["host"] == node and datetime.fromisoformat(holder["since"]).timestamp() <= int(ended)
            lock.rename(lock.with_name(f".lock-recovered-{parent}"))
        next_job = subprocess.check_output(["sbatch", "--parsable", f"--partition={partition}",
                                             "--gres=gpu:1", "pcad/iterate-amazon.sbatch",
                                             str(allocation + 1)], text=True).strip()
    write_json(RESULTS / f"recovery-{parent}.json", {"parent": parent, "state": state,
                                                       "retry": retry, "next_job": next_job,
                                                       "allocation": allocation})


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: iterate_amazon.py run ALLOCATION | recover JOB ALLOCATION PARTITION")
    if sys.argv[1] == "recover":
        recover(sys.argv[2], int(sys.argv[3]), sys.argv[4])
    else:
        code = run_iterations(int(sys.argv[2]))
        raise SystemExit(code)
