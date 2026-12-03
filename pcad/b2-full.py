"""Run complete reconstructions after the diagnostic decision, with bounded recovery."""
from datetime import datetime
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import time

import yaml

matrix = runpy.run_path(str(Path(__file__).with_name('b2-matrix.py')))
ROOT, RESULTS, PROJECT = (matrix[k] for k in ('ROOT', 'RESULTS', 'PROJECT'))
write_json = matrix['write_json']
AllocationDeadline = matrix['AllocationDeadline']
FULL = RESULTS / 'project-full'
PROGRESS = RESULTS / 'full-progress.json'


def choose_arm(comparison):
    for arm in ('e4', 'e2', 'e1'):
        if comparison['comparisons'].get(arm, {}).get('promote', False):
            return arm
    return None


def promoted_limits(cases):
    promoted = []
    targets = {c['unit'] for c in cases if c['arm'] == 'e3'}
    for uid in sorted(targets):
        control = [c for c in cases if c['unit'] == uid and c['arm'] == 'e0']
        expanded = [c for c in cases if c['unit'] == uid and c['arm'] == 'e3']
        if (len(control) == len(expanded) == 3
                and sum(c['status'] == 'done' for c in expanded) >= 2
                and sum(c['status'] == 'done' for c in control) < 2
                and sum(c['length_finishes'] for c in expanded) < sum(c['length_finishes'] for c in control)):
            promoted.append(uid)
    return promoted


def launch(partition):
    assert partition in {'tupi', 'grace', 'poti'}
    from harness.state import RunState
    with RunState(RESULTS / 'full-launcher').lock():
        if PROGRESS.exists():
            previous = json.loads(PROGRESS.read_text())
            assert previous.get('submitted_job'), 'Ambiguous prior submission: inspect Slurm before retrying'
            return previous['submitted_job']
        comparison = json.loads((RESULTS / 'comparison.json').read_text())
        selected = choose_arm(comparison)
        if selected is None:
            write_json(RESULTS / 'full-decision.json', {'submitted': False, 'reason': 'No arm met promotion criteria'})
            return None
        assert not FULL.exists(), 'Full benchmark already exists; do not overwrite it'
        FULL.mkdir()
        for rel in ('spec', 'tests', 'prompts'):
            if (PROJECT / rel).exists():
                shutil.copytree(PROJECT / rel, FULL / rel)
        cases = json.loads((RESULTS / 'progress.json').read_text())['cases']
        limits = promoted_limits(cases)
        for file in (FULL / 'spec/contracts').rglob('*.yaml'):
            data = yaml.safe_load(file.read_text(encoding='utf-8'))
            changed = False
            for unit in data['units']:
                if unit['id'] in limits:
                    unit['max_output_tokens'] = 1024
                    changed = True
            if changed:
                file.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding='utf-8')
        for arm in ('e0', selected):
            config = yaml.safe_load((PROJECT / f'{arm}.yaml').read_text())
            config['run_name'] = f'b2-full-{arm}'
            config['run']['max_milestone_repairs'] = 6
            (FULL / f'full-{arm}.yaml').write_text(yaml.safe_dump(config, sort_keys=False))
            with (RESULTS / f'full-validate-{arm}.log').open('w') as out:
                subprocess.run([sys.executable, '-m', 'harness', 'validate', '-p', str(FULL),
                                '-c', f'full-{arm}.yaml'], cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, check=True)
        progress = {'phase': 'prepared', 'selected': selected, 'promoted_output_limits': limits,
                    'runs': [], 'allocation': 1, 'maximum_allocations': 3,
                    'scope': 'Three independent full runs per arm, from scaffold; no diagnostic code seeded.'}
        write_json(PROGRESS, progress)
        job = subprocess.check_output(['sbatch', '--parsable', f'--partition={partition}',
                                      '--gres=gpu:1', 'pcad/b2-gpu.sbatch', '1', 'full'], cwd=ROOT, text=True).strip()
        progress['submitted_job'] = job
        write_json(PROGRESS, progress)
        return job


def rebuilt(report, checks):
    return (report['done'] == report['units_built_by_model']
            and report['milestones_passed'] == report['milestones_total']
            and report['escalated'] == report['blocked'] == report['pending'] == 0
            and set(checks) == {'typecheck', 'storefront-build'}
            and all(item['passed'] for item in checks.values()))


def main(allocation):
    assert 1 <= allocation <= 3
    matrix['verify_baseline']()
    progress = json.loads(PROGRESS.read_text())
    progress.update(job=os.environ['SLURM_JOB_ID'], allocation=allocation, planned_timeout=False, phase='running')
    write_json(PROGRESS, progress)
    selected = progress['selected']
    from harness.spec import load_project
    spec = load_project(FULL)
    active_model = None
    try:
        for arm in (selected, 'e0'):
            file = FULL / f'full-{arm}.yaml'
            config = yaml.safe_load(file.read_text())
            config['model']['base_url'] = 'http://' + os.environ['OLLAMA_HOST'] + '/v1'
            file.write_text(yaml.safe_dump(config, sort_keys=False))
            if active_model != config['model']['model']:
                matrix['load_model'](config['model']['model'])
                active_model = config['model']['model']
            for repetition in range(1, 4):
                name = f'b2-full-{arm}-r{repetition}'
                if any(r['run'] == name for r in progress['runs']):
                    continue
                if int(os.environ['SLURM_JOB_END_TIME']) - time.time() < 1200:
                    raise AllocationDeadline('Not enough allocation time for another run')
                run = FULL / 'runs' / name
                run.mkdir(parents=True, exist_ok=True)
                progress['active'] = name
                write_json(PROGRESS, progress)
                with (run / f"job-{os.environ['SLURM_JOB_ID']}.log").open('w') as out:
                    result = subprocess.run(['bash', 'pcad/sandbox.sh', 'complete', str(FULL),
                                             file.name, name], cwd=ROOT, stdout=out, stderr=subprocess.STDOUT)
                if result.returncode == 130:
                    raise AllocationDeadline('Harness reached allocation deadline')
                assert result.returncode in (0, 1), f'Infrastructure failure in {name}: {result.returncode}'
                report = json.loads((run / 'report.json').read_text())
                checks = json.loads((run / 'integrated-checks.json').read_text())
                assert report['units_built_by_model'] == 378 and report['units_provided'] == 510
                assert report['pending'] == 0, report
                entry = {'run': name, 'arm': arm, 'reconstructed': rebuilt(report, checks),
                         'report': report, 'integrated_checks': checks}
                units = json.loads((run / 'state/status.json').read_text())['units']
                tested = sum(u.type != 'provided' and bool(u.tests) and units[u.id]['status'] == 'done'
                             for u in spec.units.values())
                entry['accepted_with_own_tests'] = tested
                entry['accepted_without_own_tests'] = report['done'] - tested
                write_json(run / 'final-result.json', entry)
                subprocess.run(['tar', '--exclude=node_modules', '--exclude=.next', '--exclude=dist',
                                '-czf', str(run / 'workspace-source.tar.gz'), '-C', str(run / 'workspace'), '.'], check=True)
                progress['runs'].append(entry)
                write_json(PROGRESS, progress)
                print(json.dumps({'run': name, 'reconstructed': entry['reconstructed'],
                                  'done': report['done'], 'milestones': report['milestones_passed']}), flush=True)
        progress['phase'] = 'complete'
        progress.pop('active', None)
        write_json(RESULTS / 'full-comparison.json', progress)
    except AllocationDeadline:
        progress['planned_timeout'] = True
        return 75
    finally:
        write_json(PROGRESS, progress)
        matrix['verify_baseline']()
    return 0


def recover(parent, allocation, partition):
    assert parent.isdigit() and partition in {'tupi', 'grace', 'poti'} and 1 <= allocation <= 3
    row = None
    for _ in range(6):
        rows = subprocess.check_output(['sacct', '-X', '-n', '-P', '-j', parent,
                                       '--format=JobIDRaw,State,NodeList,End'], text=True,
                                       env={**os.environ, 'SLURM_TIME_FORMAT': '%s'}).splitlines()
        row = next((r.split('|') for r in rows if r.split('|')[0] == parent), None)
        if row and row[1].split()[0] not in {'RUNNING', 'PENDING', 'COMPLETING'}:
            break
        time.sleep(2)
    else:
        raise RuntimeError('Slurm accounting not ready')
    state, node, ended = row[1:4]
    progress = json.loads(PROGRESS.read_text())
    retry = progress['phase'] != 'complete' and matrix['can_resume'](
        state.split()[0], allocation, progress.get('job') == parent and progress.get('planned_timeout', False))
    next_job = None
    if retry:
        locks = list((RESULTS / 'full-controller/state').glob('.lock'))
        locks.extend((FULL / 'runs').glob('*/state/.lock'))
        for lock in locks:
            holder = json.loads(lock.read_text())
            assert holder['host'] == node and datetime.fromisoformat(holder['since']).timestamp() <= int(ended)
            lock.rename(lock.with_name(f'.lock-recovered-{parent}'))
        next_job = subprocess.check_output(['sbatch', '--parsable', f'--partition={partition}',
                                           '--gres=gpu:1', 'pcad/b2-gpu.sbatch', str(allocation + 1), 'full'], text=True).strip()
    write_json(RESULTS / f'full-recovery-{parent}.json', {'parent': parent, 'state': state,
               'retry': retry, 'next_job': next_job, 'allocation': allocation})


if __name__ == '__main__':
    if sys.argv[1] == 'recover':
        recover(sys.argv[2], int(sys.argv[3]), sys.argv[4])
    else:
        from harness.state import RunState
        with RunState(RESULTS / 'full-controller').lock():
            sys.exit(main(int(sys.argv[1])))
