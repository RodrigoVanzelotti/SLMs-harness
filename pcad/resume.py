"""Bounded Slurm recovery; model failures and cancellations never trigger retries."""
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def should_resume(state, allocation, reason, has_work):
    return allocation < 3 and has_work and (
        state == "TIMEOUT" or (state == "FAILED" and reason == "time_limit")
    )


def main():
    from harness import dag
    from harness.spec import load_project
    from harness.state import RunState
    from harness.report import summarize, render

    parent, allocation, partition = sys.argv[1:]
    allocation = int(allocation)
    assert parent.isdigit() and 1 <= allocation <= 3
    for attempt in range(6):
        rows = subprocess.check_output([
            "sacct", "-X", "-n", "-P", "-j", parent,
            "--format=JobIDRaw,State,NodeList,End",
        ], text=True, env={**os.environ, "SLURM_TIME_FORMAT": "%s"}).splitlines()
        row = next((row.split("|") for row in rows if row.split("|")[0] == parent), None)
        if row and row[1].split()[0] not in {"RUNNING", "COMPLETING", "PENDING"}:
            _, state, node, ended, *_ = row
            state = state.split()[0]
            break
        time.sleep(2)
    else:
        raise RuntimeError("Slurm accounting has not recorded the finished allocation")
    project = load_project(Path("projects/amazon-mvp").resolve())
    run = project.root / "runs/pcad-qwen25-7b-r1"
    outcome = run / f"allocation-{parent}.json"
    reason = json.loads(outcome.read_text())["reason"] if outcome.exists() else None
    saved = RunState(run)
    statuses = saved.statuses(project.units)
    statuses = {uid: "pending" if status == "in_progress" else status for uid, status in statuses.items()}
    ready = dag.ready(project.units, statuses)
    milestones = any(
        saved.data["milestones"].get(mid, {}).get("status", "pending") == "pending"
        and all(statuses[uid] in dag.DONE for uid in dag.closure(project.units, milestone.after))
        for mid, milestone in project.milestones.items()
    )
    retry = should_resume(state, allocation, reason, bool(ready) or milestones)
    result = {"parent": parent, "state": state, "allocation": allocation, "reason": reason, "retry": retry}
    if retry:
        lock = run / "state/.lock"
        if lock.exists():
            holder = json.loads(lock.read_text())
            assert holder["host"] == node and datetime.fromisoformat(holder["since"]).timestamp() <= int(ended), "Lock does not belong to the finished allocation"
            lock.rename(lock.with_name(f".lock-recovered-{parent}"))
        result["next_job"] = subprocess.check_output([
            "sbatch", "--parsable", f"--partition={partition}", "--gres=gpu:1",
            "pcad/amazon-mvp.sbatch", "full", str(allocation + 1),
        ], text=True).strip()
    summary = summarize(project, saved, run.name)
    (run / "report.json").write_text(json.dumps(summary, indent=2) + "\n")
    (run / "report.txt").write_text(render(summary) + "\n")
    rebuilt = summary["done"] == summary["units_built_by_model"] and summary["milestones_passed"] == summary["milestones_total"]
    (run / "experiment.md").write_text(
        f"# Amazon MVP — {run.name}\n\n"
        f"Model units: {summary['done']}/{summary['units_built_by_model']} passed; "
        f"{summary['escalated']} escalated, {summary['blocked']} blocked, {summary['pending']} pending.\n"
        f"Provided units: {summary['units_provided']} (excluded from model success).\n"
        f"Milestones: {summary['milestones_passed']}/{summary['milestones_total']}.\n\n"
        f"Full reconstruction verified: {rebuilt}. Automatic continuation queued: {retry}.\n"
        f"Last Slurm job: {parent}, state {state}, allocation {allocation}/3.\n\n"
        "Model: qwen2.5-coder:7b Q4_K_M, configured context 32768. "
        "Allocation/model manifests and GPU logs are in pcad/results/. "
        "Runtime packages are recorded in pcad/results/runtime-explicit.txt.\n\n"
        "No model implementations were completed manually. Passing the declared tests "
        "does not establish behavior outside their coverage. See report.json for tokens, "
        "calls, attempts and failure stages; state/ for the full exchange history.\n"
    )
    if not retry and (run / "workspace").exists():
        subprocess.run([
            "tar", "--exclude=node_modules", "--exclude=.next", "--exclude=dist", "-czf",
            str(run / "workspace-source.tar.gz"), "-C", str(run / "workspace"), ".",
        ], check=True)
    Path(f"pcad/results/recovery-{parent}.json").write_text(json.dumps(result, indent=2) + "\n")
    comparisons = [summarize(project, RunState(path), path.name) for path in sorted(run.parent.iterdir()) if (path / "state/status.json").is_file()]
    Path("pcad/results/all-runs.json").write_text(json.dumps(comparisons, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
