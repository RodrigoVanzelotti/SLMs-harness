"""Finite PCAD loop for the storefront pages needed by the visual MVP."""
from __future__ import annotations

import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness import dag
from harness.spec import load_project
from harness.state import RunState
from pcad.b2 import seed_state, write_json
from pcad.iterate_amazon import failed_code

PROJECT = ROOT / "projects/amazon-mvp"
RESULTS = ROOT / "pcad/results/visual-loop"
CONTROL = RESULTS / "controller.json"
SOURCE_RUN = "pcad-amazon-iterate-r3-qwen14b-explore09"
TARGETS = (
    "sf.components.amazon.product-card.ProductCard",
    "sf.components.amazon.product-collections.ProductCollections",
    "sf.components.amazon.product-section.ProductSection",
    "sf.features.cart.cart-content.CartContent",
    "sf.features.product.product-gallery.ProductGallery",
)
STRATEGIES = (
    ("qwen14b-visual-fix", "qwen2.5-coder:14b", 0.7),
    ("qwen14b-visual-explore", "qwen2.5-coder:14b", 0.9),
)
MAX_ALLOCATIONS = 2


def visual_scope() -> set[str]:
    return dag.closure(load_project(PROJECT).units, TARGETS)


def seed_visual(source: Path, destination: Path) -> None:
    if destination.exists():
        return
    seed_state(source, destination)
    source_data = json.loads((source / "state/status.json").read_text(encoding="utf-8"))
    state = RunState(destination)
    scope = visual_scope()
    with state.lock():
        for uid in scope:
            old = source_data["units"].get(uid, {"status": "pending"})
            if old.get("status") in {"done", "provided"}:
                continue
            entry = {"status": "pending", "attempts": 0, "rounds": old.get("rounds", 0)}
            for key in ("last_stage", "last_error", "last_code"):
                if old.get(key) is not None:
                    entry[key] = old[key]
            if old.get("status") == "escalated" and not entry.get("last_code"):
                entry["last_code"] = failed_code(source, uid, old)
            state.data["units"][uid] = entry
        state.save()
        state.log("visual_seed", source_run=source.name, targets=list(TARGETS), scope=len(scope))


def make_config(index: int) -> tuple[str, str, str]:
    strategy, model, exploration = STRATEGIES[index]
    run_name = f"pcad-amazon-visual-r{index + 1}-{strategy}"
    config = yaml.safe_load((PROJECT / "harness.pcad-qwen14b.yaml").read_text(encoding="utf-8"))
    config["run_name"] = run_name
    config["model"]["model"] = model
    config["model"]["exploration_temperature"] = exploration
    config["budget"]["max_error_tokens"] = 2800
    config["run"]["max_milestone_repairs"] = 0
    name = f"harness.pcad-visual-{index + 1}.yaml"
    (PROJECT / name).write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return strategy, run_name, name


def summarize(run_dir: Path) -> dict:
    project = load_project(PROJECT)
    statuses = json.loads((run_dir / "state/status.json").read_text(encoding="utf-8"))["units"]
    scope = visual_scope()
    blocked = dag.blocked(project.units, {uid: entry.get("status", "pending")
                                          for uid, entry in statuses.items()})
    counts = {"done": 0, "escalated": 0, "blocked": 0, "pending": 0, "provided": 0}
    for uid in scope:
        status = statuses.get(uid, {}).get("status", "pending")
        if uid in blocked:
            status = "blocked"
        counts[status if status in counts else "pending"] += 1
    counts["scope"] = len(scope)
    counts["complete"] = all(statuses.get(uid, {}).get("status") in {"done", "provided"}
                             for uid in scope)
    counts["targets"] = {uid: statuses.get(uid, {}).get("status", "pending") for uid in TARGETS}
    return counts


def run(allocation: int) -> int:
    RESULTS.mkdir(parents=True, exist_ok=True)
    if CONTROL.exists():
        control = json.loads(CONTROL.read_text(encoding="utf-8"))
    else:
        control = {"phase": "running", "strategy_index": 0, "source_run": SOURCE_RUN,
                   "rounds": [], "allocation": allocation}
    if control["phase"] != "running":
        raise SystemExit(f"visual loop is {control['phase']}; refusing a duplicate run")
    control.update(job=os.environ["SLURM_JOB_ID"], allocation=allocation, planned_timeout=False)
    write_json(CONTROL, control)
    matrix = runpy.run_path(str(ROOT / "pcad/b2-matrix.py"))

    while control["strategy_index"] < len(STRATEGIES):
        index = control["strategy_index"]
        strategy, run_name, config = make_config(index)
        run_dir = PROJECT / "runs" / run_name
        seed_visual(PROJECT / "runs" / control["source_run"], run_dir)
        control.update(active_run=run_name, active_strategy=strategy)
        write_json(CONTROL, control)
        matrix["load_model"](STRATEGIES[index][1])
        log = RESULTS / f"{run_name}-job-{os.environ['SLURM_JOB_ID']}.log"
        command = ["bash", "pcad/sandbox.sh", "visual", str(PROJECT), config, run_name, *TARGETS]
        with log.open("w", encoding="utf-8") as output:
            result = subprocess.run(command, cwd=ROOT, stdout=output, stderr=subprocess.STDOUT)
        if result.returncode == 130:
            control.update(planned_timeout=True, last_exit="time_limit")
            write_json(CONTROL, control)
            return 75
        if result.returncode not in (0, 1):
            control.update(phase="infrastructure_failure", last_exit=result.returncode)
            write_json(CONTROL, control)
            return result.returncode
        summary = summarize(run_dir)
        control["rounds"].append({"strategy": strategy, "run": run_name, **summary,
                                  "log": str(log.relative_to(ROOT))})
        control.update(source_run=run_name, active_run=None, active_strategy=None)
        if summary["complete"]:
            control["phase"] = "complete"
            write_json(CONTROL, control)
            write_json(RESULTS / "final-report.json", control)
            return 0
        control["strategy_index"] += 1
        write_json(CONTROL, control)

    control.update(phase="exhausted", reason="Visual scope still has unresolved dependencies.")
    write_json(CONTROL, control)
    write_json(RESULTS / "final-report.json", control)
    return 1


def recover(parent: str, allocation: int, partition: str) -> None:
    assert parent.isdigit() and partition in {"tupi", "grace", "poti"}
    state = subprocess.check_output(
        ["sacct", "-X", "-n", "-P", "-j", parent, "--format=JobIDRaw,State"], text=True
    ).splitlines()[0].split("|")[1].split()[0]
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    retry = (allocation < MAX_ALLOCATIONS and control.get("phase") == "running"
             and control.get("planned_timeout") and state in {"FAILED", "TIMEOUT"})
    next_job = None
    if retry:
        next_job = subprocess.check_output(
            ["sbatch", "--parsable", f"--partition={partition}", "--gres=gpu:1",
             "pcad/visual-amazon.sbatch", str(allocation + 1)], text=True
        ).strip()
    write_json(RESULTS / f"recovery-{parent}.json",
               {"parent": parent, "state": state, "retry": retry, "next_job": next_job})


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("usage: visual_amazon.py run ALLOCATION | recover JOB ALLOCATION PARTITION")
    if sys.argv[1] == "recover":
        recover(sys.argv[2], int(sys.argv[3]), sys.argv[4])
    else:
        raise SystemExit(run(int(sys.argv[2])))
