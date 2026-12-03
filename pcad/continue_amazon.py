"""Second bounded full-project rescue, starting from the best Qwen 14B run."""
from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pcad.iterate_amazon as core

PROJECT = ROOT / "projects/amazon-mvp"
RESULTS = ROOT / "pcad/results/continuation"
CONTROL = RESULTS / "controller.json"
SOURCE_RUN = "pcad-amazon-iterate-r3-qwen14b-explore09"
MAX_ALLOCATIONS = 2
STRATEGIES = (
    ("qwen14b-deepfix", "harness.pcad-qwen14b.yaml", "qwen2.5-coder:14b", 0.4),
    ("qwen14b-diverse", "harness.pcad-qwen14b.yaml", "qwen2.5-coder:14b", 0.95),
)


def strategy_config(index: int) -> tuple[str, str, str]:
    name, base, model, exploration = STRATEGIES[index]
    run_name = f"pcad-amazon-continue-r{index + 1}-{name}"
    config = yaml.safe_load((PROJECT / base).read_text(encoding="utf-8"))
    config["run_name"] = run_name
    config["model"].update(model=model, max_output_tokens=4096,
                           temperature=0.1 if index == 0 else 0.2,
                           exploration_temperature=exploration)
    config["budget"]["max_error_tokens"] = 4000
    config["run"].update(samples=5, max_attempts=4)
    config_path = f"harness.pcad-continuation-{index + 1}.yaml"
    (PROJECT / config_path).write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return name, run_name, config_path


def configure_core() -> None:
    core.PROJECT = PROJECT
    core.RESULTS = RESULTS
    core.CONTROL = CONTROL
    core.SOURCE_RUN = SOURCE_RUN
    core.MAX_ALLOCATIONS = MAX_ALLOCATIONS
    core.STRATEGIES = STRATEGIES
    core.strategy_config = strategy_config


def recover(parent: str, allocation: int, partition: str) -> None:
    assert parent.isdigit() and partition in {"tupi", "grace", "poti"}
    rows = subprocess.check_output(
        ["sacct", "-X", "-n", "-P", "-j", parent,
         "--format=JobIDRaw,State,NodeList,End"], text=True,
        env={**os.environ, "SLURM_TIME_FORMAT": "%s"},
    ).splitlines()
    row = next(parts for line in rows if (parts := line.split("|"))[0] == parent)
    state, node, ended = row[1:4]
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    retry = (control.get("job") == parent
             and core.can_resume(state.split()[0], allocation, control["phase"],
                                 control.get("planned_timeout", False)))
    next_job = None
    if retry:
        run_name = control.get("active_run")
        lock = PROJECT / "runs" / run_name / "state/.lock" if run_name else None
        if lock and lock.exists():
            holder = json.loads(lock.read_text(encoding="utf-8"))
            assert holder["host"] == node
            assert datetime.fromisoformat(holder["since"]).timestamp() <= int(ended)
            lock.rename(lock.with_name(f".lock-recovered-{parent}"))
        next_job = subprocess.check_output(
            ["sbatch", "--parsable", f"--partition={partition}", "--exclude=tupi2",
             "--gres=gpu:1", "pcad/continue-amazon.sbatch", str(allocation + 1)], text=True
        ).strip()
    core.write_json(RESULTS / f"recovery-{parent}.json",
                    {"parent": parent, "state": state, "retry": retry,
                     "next_job": next_job, "allocation": allocation})


if __name__ == "__main__":
    configure_core()
    if len(sys.argv) < 2:
        raise SystemExit("usage: continue_amazon.py run ALLOCATION | recover JOB ALLOCATION PARTITION")
    if sys.argv[1] == "recover":
        recover(sys.argv[2], int(sys.argv[3]), sys.argv[4])
    else:
        raise SystemExit(core.run_iterations(int(sys.argv[2])))
