"""Finite, checkpointed diagnostics. Only the harness writes generated implementations."""
from datetime import datetime
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import time
import urllib.request

helper = runpy.run_path(str(Path(__file__).with_name('b2.py')))
ROOT, PROJECT = helper['ROOT'], helper['DEST']
write_json, seed_state = helper['write_json'], helper['seed_state']
VARIED = helper['VARIED']
RESULTS = PROJECT.parent
PROGRESS = RESULTS / 'progress.json'


class AllocationDeadline(RuntimeError):
    """Only allocation deadlines qualify for automatic operational resubmission."""


def verify_baseline():
    manifest = json.loads((RESULTS / 'manifest.json').read_text())
    for rel, digest in manifest['baseline_hashes'].items():
        assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == digest, rel


def can_resume(state, allocation, planned=False):
    return allocation < 5 and (state == 'TIMEOUT' or (state == 'FAILED' and planned))


def load_model(name):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = 'http://' + os.environ['OLLAMA_HOST']
    request = urllib.request.Request(base + '/api/generate', data=json.dumps({
        'model': name, 'prompt': '', 'keep_alive': -1, 'stream': False,
        'options': {'num_ctx': 32768},
    }).encode(), headers={'Content-Type': 'application/json'})
    with opener.open(request, timeout=2400) as response:
        json.load(response)
    with opener.open(base + '/api/ps', timeout=30) as response:
        loaded = json.load(response)
    model = next(m for m in loaded['models'] if m['name'] == name)
    tags = json.loads((ROOT / 'pcad/results/b2-download-models.json').read_text())['models']
    expected = next(m for m in tags if m['name'] == name)
    assert model['digest'] == expected['digest'], model
    assert model['context_length'] == 32768 and model['size_vram'] >= model['size'], model
    display = subprocess.check_output(['ollama', 'ps'], text=True)
    assert '100% GPU' in display, display
    write_json(RESULTS / f"model-{os.environ['SLURM_JOB_ID']}-{name.split(':')[-1]}.json", loaded)


def run_case(project, arm, name, target, source):
    run = project / 'runs' / name
    if not run.exists():
        seed_state(source, run, target)
    command = ['bash', 'pcad/sandbox.sh', 'panel', str(project), f'{arm}.yaml', name, target]
    with (run / f"job-{os.environ['SLURM_JOB_ID']}.log").open('w') as out:
        result = subprocess.run(command, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT)
    if result.returncode == 130:
        raise AllocationDeadline('Harness stopped at the allocation deadline')
    assert result.returncode in (0, 1), f'Infrastructure failure: {run}, exit {result.returncode}'
    data = json.loads((run / 'state/status.json').read_text())
    entry = data['units'][target]
    assert entry['status'] in ('done', 'escalated'), entry
    events = [json.loads(l) for l in (run / 'state/log.jsonl').read_text().splitlines()]
    calls = [e for e in events if e['event'] == 'llm_call']
    assert all(e['unit'] == target for e in calls), 'Model called outside the selected target'
    candidates = [e for e in events if e['event'] == 'candidate' and e['unit'] == target]
    replies = []
    for file in (run / 'state/attempts' / target).glob('*.md'):
        reply = file.read_text(encoding='utf-8').split('## reply', 1)[1]
        for section in ('sanitize', 'notes', 'error'):
            reply = reply.split(f'\n## {section}\n', 1)[0]
        replies.append(hashlib.sha256(reply.strip().encode()).hexdigest())
    result = {'run': name, 'arm': arm, 'unit': target, 'status': entry['status'],
              'llm_calls': len(calls), 'prompt_tokens': sum(e['prompt_tokens'] for e in calls),
              'completion_tokens': sum(e['completion_tokens'] for e in calls),
              'length_finishes': sum(e['finish_reason'] == 'length' for e in calls),
              'first_sample_pass': bool(candidates and candidates[0]['ok']),
              'first_attempt_pass': any(e['ok'] and e['attempt'] == 1 for e in candidates),
              'distinct_exact_replies': len(set(replies)),
              'failure_stages': dict(Counter(e['stage'] for e in candidates if not e['ok'])),
              'check_seconds': round(sum(e['check_s'] for e in candidates), 3),
              'llm_seconds': round(sum(e['latency_s'] for e in calls), 3)}
    write_json(run / 'target-result.json', result)
    # Dependency installs are reproducible and are not generated source or checkpoints.
    for rel in ('node_modules', 'apps/api/node_modules', 'apps/storefront/node_modules',
                'packages/api-contract/node_modules', 'packages/config-schema/node_modules',
                'database/node_modules'):
        directory = run / 'workspace' / rel
        if directory.is_symlink():
            directory.unlink()
        elif directory.is_dir():
            shutil.rmtree(directory)
    return result


def summarize(cases):
    by_arm = {}
    for case in cases:
        by_arm.setdefault(case['arm'], {}).setdefault(case['unit'], []).append(case['status'])
    robust = {arm: sorted(uid for uid, values in units.items() if values.count('done') >= 2)
              for arm, units in by_arm.items()}
    control = set(robust.get('e0', []))
    comparisons = {}
    for arm in ('e1', 'e2', 'e4'):
        if arm not in robust:
            continue
        reference = set(robust.get('e2', [])) if arm == 'e4' else control
        accepted = set(robust.get(arm, []))
        gained, lost = accepted - reference, reference - accepted
        comparisons[arm] = {'gained': sorted(gained), 'lost': sorted(lost),
                            'promote': len(gained) - len(lost) >= 3 and len(lost) <= 1}
    return {'robust_passes': robust, 'comparisons': comparisons,
            'scope': 'Diagnostic targets only; dependency code is not model success in these runs.'}


def main():
    verify_baseline()
    progress = json.loads(PROGRESS.read_text()) if PROGRESS.exists() else {'cases': [], 'phase': 'sentinel'}
    allocation = int(sys.argv[1])
    assert 1 <= allocation <= 5
    progress['allocation'] = allocation
    progress['job'] = os.environ['SLURM_JOB_ID']
    progress['planned_timeout'] = False
    progress['dependency_seed_model'] = 'qwen2.5-coder:14b'
    write_json(PROGRESS, progress)
    for project in (PROJECT, PROJECT.with_name('project-e3')):
        for arm in ('e0', 'e1', 'e2', 'e3', 'sentinel-14b', 'e4'):
            import yaml
            file = project / f'{arm}.yaml'
            config = yaml.safe_load((project / ('e2.yaml' if arm in ('sentinel-14b', 'e4') else file.name)).read_text())
            if arm == 'e4':
                config['budget']['max_error_tokens'] = 2800
            config['run_name'] = f'b2-{arm}'
            config['model']['base_url'] = 'http://' + os.environ['OLLAMA_HOST'] + '/v1'
            file.write_text(yaml.safe_dump(config, sort_keys=False))
    # Validate GPU residency before spending any calls on either comparison.
    load_model('qwen2.5-coder:14b')
    sentinel = PROJECT / 'runs/b2-sentinel-14b'
    if not (sentinel / 'target-result.json').exists():
        result = run_case(PROJECT, 'sentinel-14b', sentinel.name, VARIED,
                          helper['BASE'] / 'runs/pcad-qwen25-7b-r1')
        assert result['status'] == 'done', 'Sentinel exhausted its budget; investigate before continuing'
    else:
        assert json.loads((sentinel / 'target-result.json').read_text())['status'] == 'done'
    # Recheck direct dependencies using the repaired-by-SLM helper, before freezing the snapshot.
    audit = PROJECT / 'runs/b2-validated-audit-14b'
    if not (audit / 'dependency-audit.json').exists():
        if not audit.exists():
            seed_state(sentinel, audit)
        result = subprocess.run(['bash', 'pcad/sandbox.sh', 'audit', str(PROJECT), 'e0.yaml', audit.name], cwd=ROOT)
        if result.returncode == 130:
            raise AllocationDeadline('Audit stopped at the allocation deadline')
        result.check_returncode()
    audited = json.loads((audit / 'dependency-audit.json').read_text())
    assert audited[VARIED]['result'] == 'passed', audited[VARIED]
    from harness import dag
    from harness.spec import load_project
    project_spec = load_project(PROJECT)
    targets = json.loads((PROJECT / 'panel.json').read_text())
    priorities = ['ProductImage', 'authClient', 'pageWindow', 'CorporateBody', 'productPresentation']
    order = {name: index for index, name in enumerate(priorities)}
    failed = {uid for uid, result in audited.items() if result['result'] == 'failed'}
    excluded = {uid: sorted(dag.closure(project_spec.units, [uid]) & failed) for uid in targets}
    progress['excluded_for_dependency_failure'] = {uid: deps for uid, deps in excluded.items() if deps}
    allowed = sorted((uid for uid in targets if not excluded[uid]),
                     key=lambda uid: (order.get(uid.split('.')[-1], len(priorities)), uid))
    progress['phase'] = 'panel'
    write_json(PROGRESS, progress)
    finished = {case['run'] for case in progress['cases']}
    active_model = 'qwen2.5-coder:14b'
    try:
        for arm in ('e0', 'e1', 'e3', 'e2', 'e4'):
            if arm == 'e4':
                comparisons = summarize(progress['cases'])['comparisons']
                if not all(comparisons.get(a, {}).get('promote', False) for a in ('e1', 'e2')):
                    continue
            model = 'qwen2.5-coder:14b' if arm in ('e2', 'e4') else 'qwen2.5-coder:7b'
            if model != active_model:
                load_model(model)
                active_model = model
            selected = [uid for uid in allowed if arm != 'e3' or uid in (
                'api.reviews.review-rules.summarize', 'sf.features.cart.cart-client.cartClient')]
            for repetition in range(1, 4):
                for index, uid in enumerate(selected):
                    name = f'b2-{arm}-r{repetition}-u{targets.index(uid):02d}'
                    if name in finished:
                        continue
                    if int(os.environ['SLURM_JOB_END_TIME']) - time.time() < 1200:
                        raise AllocationDeadline('Not enough allocation time for another diagnostic case')
                    progress['active'] = {'run': name, 'unit': uid, 'arm': arm}
                    write_json(PROGRESS, progress)
                    project = PROJECT.with_name('project-e3') if arm == 'e3' else PROJECT
                    case = run_case(project, arm, name, uid, sentinel)
                    progress['cases'].append(case)
                    finished.add(name)
                    write_json(PROGRESS, progress)
                    print(json.dumps(case), flush=True)
        progress['phase'] = 'complete'
        progress.pop('active', None)
        write_json(RESULTS / 'comparison.json', summarize(progress['cases']))
    except AllocationDeadline:
        progress['planned_timeout'] = True
        write_json(PROGRESS, progress)
        return 75
    finally:
        write_json(PROGRESS, progress)
        verify_baseline()
    return 0


def execute():
    try:
        return main()
    except AllocationDeadline:
        progress = json.loads(PROGRESS.read_text())
        progress['planned_timeout'] = True
        write_json(PROGRESS, progress)
        return 75


def recover(parent, allocation, partition):
    assert parent.isdigit() and partition in {'tupi', 'grace', 'poti'}
    rows = subprocess.check_output(['sacct', '-X', '-n', '-P', '-j', parent,
                                   '--format=JobIDRaw,State,NodeList,End'], text=True,
                                   env={**os.environ, 'SLURM_TIME_FORMAT': '%s'}).splitlines()
    row = next(r.split('|') for r in rows if r.split('|')[0] == parent)
    state, node, ended = row[1:4]
    progress = json.loads(PROGRESS.read_text()) if PROGRESS.exists() else {}
    retry = can_resume(state.split()[0], allocation,
                       progress.get('job') == parent and progress.get('planned_timeout', False))
    if progress.get('phase') == 'complete':
        retry = False
    if retry:
        locks = list((RESULTS / 'controller/state').glob('.lock'))
        for project in (PROJECT, PROJECT.with_name('project-e3')):
            locks.extend((project / 'runs').glob('*/state/.lock'))
        for lock in locks:
            holder = json.loads(lock.read_text())
            assert holder['host'] == node and datetime.fromisoformat(holder['since']).timestamp() <= int(ended)
            lock.rename(lock.with_name(f'.lock-recovered-{parent}'))
        next_job = subprocess.check_output(['sbatch', '--parsable', f'--partition={partition}',
                                           '--gres=gpu:1', 'pcad/b2-gpu.sbatch', str(allocation + 1)], text=True).strip()
    else:
        next_job = None
    next_phase_job = None
    if state.split()[0] == 'COMPLETED' and progress.get('phase') == 'complete':
        next_phase_job = runpy.run_path(str(Path(__file__).with_name('b2-full.py')))['launch'](partition)
    write_json(RESULTS / f'recovery-{parent}.json', {'parent': parent, 'state': state,
               'retry': retry, 'next_job': next_job, 'next_phase_job': next_phase_job, 'allocation': allocation})


if __name__ == '__main__':
    if sys.argv[1] == 'recover':
        recover(sys.argv[2], int(sys.argv[3]), sys.argv[4])
    else:
        from harness.state import RunState
        with RunState(RESULTS / 'controller').lock():
            sys.exit(execute())
