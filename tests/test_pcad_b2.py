import json
from pathlib import Path
import runpy

import pytest


MODULE = Path(__file__).resolve().parents[1] / 'pcad/b2.py'


@pytest.fixture
def hidden_personal_paths(monkeypatch):
    exists = Path.exists

    def in_namespace(path):
        if path.as_posix() in {'/home/users/rpvanzelotti/.ssh', '/home/users/rpvanzelotti/dev/amazon-original'}:
            return False
        return exists(path)

    monkeypatch.setattr(Path, 'exists', in_namespace)


def test_snapshot_carries_dependencies_without_target_answers_or_claims(tmp_path):
    seed = runpy.run_path(str(MODULE))['seed_state']
    source = tmp_path / 'source'
    state = source / 'state'
    (state / 'accepted').mkdir(parents=True)
    (state / 'status.json').write_text(json.dumps({
        'units': {'dep': {'status': 'done', 'attempts': 1},
                  'target': {'status': 'done', 'attempts': 3},
                  'failed': {'status': 'escalated'}, 'static': {'status': 'provided'}},
        'milestones': {'integration': {'status': 'done'}},
    }))
    for name in ('dep', 'target'):
        (state / f'accepted/{name}.txt').write_text(name)
    before = (state / 'status.json').read_bytes()
    destination = tmp_path / 'new-run'
    seed(source, destination, 'target')
    data = json.loads((destination / 'state/status.json').read_text())
    assert set(data['units']) == {'dep', 'static'}
    assert data['milestones'] == {}
    assert [p.name for p in (destination / 'state/accepted').iterdir()] == ['dep.txt']
    assert not (destination / 'state/attempts').exists()
    assert (state / 'status.json').read_bytes() == before
    with pytest.raises(AssertionError, match='already exists'):
        seed(source, destination, 'target')


@pytest.mark.parametrize('state,allocation,planned,expected', [
    ('TIMEOUT', 1, False, True), ('TIMEOUT', 4, False, True),
    ('TIMEOUT', 5, False, False),
    ('FAILED', 2, True, True), ('FAILED', 1, False, False),
    ('CANCELLED', 1, True, False), ('COMPLETED', 1, False, False),
])
def test_panel_recovery_is_finite_and_does_not_retry_model_failures(state, allocation, planned, expected):
    matrix = runpy.run_path(str(MODULE.with_name('b2-matrix.py')))
    assert matrix['can_resume'](state, allocation, planned) is expected


def test_panel_selection_requires_repeated_gains_and_limits_regressions():
    summarize = runpy.run_path(str(MODULE.with_name('b2-matrix.py')))['summarize']
    cases = []
    for arm, passed in [('e0', ['a']), ('e1', ['a', 'b', 'c', 'd']), ('e2', ['b', 'c', 'd'])]:
        for uid in ('a', 'b', 'c', 'd'):
            for repetition in range(3):
                # The third repetition can fail without selecting a one-off success.
                cases.append({'arm': arm, 'unit': uid, 'status': 'done' if uid in passed and repetition < 2 else 'escalated'})
    result = summarize(cases)
    assert result['comparisons']['e1']['promote'] is True
    assert result['comparisons']['e1']['gained'] == ['b', 'c', 'd']
    assert result['comparisons']['e2']['promote'] is False  # three gains minus one loss


def test_interrupted_snapshot_never_publishes_partial_state(tmp_path, monkeypatch):
    module = runpy.run_path(str(MODULE))
    source = tmp_path / 'source'
    (source / 'state').mkdir(parents=True)
    (source / 'state/status.json').write_text(json.dumps({'units': {'dep': {'status': 'done'}}}))

    def interrupted(*args):
        raise OSError('simulated copy interruption')

    monkeypatch.setattr(module['shutil'], 'copyfile', interrupted)
    destination = tmp_path / 'new-run'
    with pytest.raises(OSError, match='interruption'):
        module['seed_state'](source, destination)
    assert not destination.exists()


def test_complete_run_selection_and_output_limits_require_observed_gains():
    module = runpy.run_path(str(MODULE.with_name('b2-full.py')))
    choose = module['choose_arm']
    assert choose({'comparisons': {}}) is None
    assert choose({'comparisons': {'e1': {'promote': True}, 'e2': {'promote': True}}}) == 'e2'
    assert choose({'comparisons': {'e2': {'promote': True}, 'e4': {'promote': True}}}) == 'e4'
    cases = [dict(unit='a', arm=arm, status=status, length_finishes=length)
             for arm, status, length in [('e0', 'escalated', 1), ('e3', 'done', 0)]
             for _ in range(3)]
    assert module['promoted_limits'](cases) == ['a']
    assert module['promoted_limits'](cases[:-1]) == []
    for case in cases:
        case['length_finishes'] = 0
    assert module['promoted_limits'](cases) == []


def test_reconstruction_requires_units_milestones_and_both_integrated_checks():
    rebuilt = runpy.run_path(str(MODULE.with_name('b2-full.py')))['rebuilt']
    report = dict(done=378, units_built_by_model=378, milestones_passed=44, milestones_total=44,
                  escalated=0, blocked=0, pending=0)
    checks = {'typecheck': {'passed': True}, 'storefront-build': {'passed': True}}
    assert rebuilt(report, checks)
    assert not rebuilt({**report, 'done': 377}, checks)
    assert not rebuilt({**report, 'milestones_passed': 43}, checks)
    assert not rebuilt({**report, 'blocked': 1}, checks)
    assert not rebuilt(report, {'typecheck': {'passed': True}})
    assert not rebuilt(report, {**checks, 'storefront-build': {'passed': False}})


def test_assessment_uses_explicit_run_without_changing_accepted_code(tmp_path, monkeypatch, hidden_personal_paths):
    import sys
    from types import SimpleNamespace
    import harness.orchestrator

    run = tmp_path / 'b2-full-e2-r1'
    (run / 'state/accepted').mkdir(parents=True)
    state = run / 'state/status.json'
    state.write_text('{"units": {}}')
    accepted = run / 'state/accepted/a.txt'
    accepted.write_text('generated code')
    recorded = []

    def factory(project, config_file, run_name):
        recorded.append((project, config_file, run_name))
        return SimpleNamespace(workspace=SimpleNamespace(test_path=lambda path: Path(path)),
                               checker=SimpleNamespace(run_tests=lambda tests: (True, 'passed')))

    monkeypatch.setattr(harness.orchestrator, 'Orchestrator', factory)
    monkeypatch.setattr(sys, 'argv', ['assess.py', 'assess', str(tmp_path), 'full-e2.yaml', str(run)])
    runpy.run_path(str(MODULE.with_name('assess.py')), run_name='__main__')
    assert recorded == [(tmp_path, 'full-e2.yaml', run.name)]
    assert state.read_text() == '{"units": {}}'
    assert accepted.read_text() == 'generated code'
    checks = json.loads((run / 'integrated-checks.json').read_text())
    assert all(c['passed'] for c in checks.values())


def test_complete_wrapper_assesses_before_stopping_the_disposable_database(tmp_path, monkeypatch, hidden_personal_paths):
    import os
    import signal
    import subprocess
    import sys
    import time
    from types import SimpleNamespace
    import harness.cli

    events = []
    run = tmp_path / 'b2-full-e2-r1'
    run.mkdir()
    monkeypatch.setattr(sys, 'argv', ['run.py', 'complete', str(tmp_path), 'full-e2.yaml', str(run)])
    monkeypatch.setenv('SLURM_JOB_ID', '123')
    monkeypatch.setenv('SLURM_JOB_END_TIME', str(int(time.time()) + 3600))
    monkeypatch.delenv('SSH_AUTH_SOCK', raising=False)
    monkeypatch.setattr(signal, 'SIGALRM', 14, raising=False)
    monkeypatch.setattr(signal, 'signal', lambda *args: None)
    monkeypatch.setattr(signal, 'alarm', lambda *args: None, raising=False)

    def command(args, **kwargs):
        events.append(args[0] + ':' + args[-1])
        return SimpleNamespace(returncode=0)

    def assess(path, **kwargs):
        assert path == '/assess.py'
        assert sys.argv == ['/assess.py', 'assess', str(tmp_path), 'full-e2.yaml', str(run)]
        assert os.environ['DATABASE_URL'].startswith('postgresql://amazon_mvp@127.0.0.1:')
        events.append('assessment')

    original_run_path = runpy.run_path
    monkeypatch.setattr(subprocess, 'run', command)
    monkeypatch.setattr(harness.cli, 'main', lambda args: 0)
    monkeypatch.setattr(runpy, 'run_path', assess)
    with pytest.raises(SystemExit) as result:
        original_run_path(str(MODULE.with_name('run.py')), run_name='__main__')
    assert result.value.code == 0
    assert events.index('pg_ctl:start') < events.index('assessment') < events.index('pg_ctl:stop')
    assert json.loads((run / 'allocation-123.json').read_text())['exit_code'] == 0


def test_full_launch_starts_from_scaffold_and_does_not_duplicate_submission(tmp_path, monkeypatch):
    import subprocess
    import yaml

    launch = runpy.run_path(str(MODULE.with_name('b2-full.py')))['launch']
    results = tmp_path / 'results'
    source = results / 'project'
    (source / 'spec/contracts').mkdir(parents=True)
    (source / 'tests').mkdir()
    (source / 'runs/diagnostic/state/accepted').mkdir(parents=True)
    (source / 'runs/diagnostic/state/accepted/a.txt').write_text('do not seed this code')
    (source / 'spec/contracts/a.yaml').write_text(yaml.safe_dump({'units': [{'id': 'a', 'max_output_tokens': 512}]}))
    for arm, model in [('e0', '7b'), ('e2', '14b')]:
        (source / f'{arm}.yaml').write_text(yaml.safe_dump({
            'model': {'model': model, 'context_window': 32768}, 'run': {'max_milestone_repairs': 0}}))
    (results / 'comparison.json').write_text(json.dumps({'comparisons': {'e2': {'promote': True}}}))
    (results / 'progress.json').write_text(json.dumps({'cases': []}))
    for key, value in {'ROOT': tmp_path, 'RESULTS': results, 'PROJECT': source,
                       'FULL': results / 'project-full', 'PROGRESS': results / 'full-progress.json'}.items():
        monkeypatch.setitem(launch.__globals__, key, value)
    submissions = []
    monkeypatch.setattr(subprocess, 'run', lambda *a, **k: None)

    def submit(args, **kwargs):
        submissions.append(args)
        return '123\n'

    monkeypatch.setattr(subprocess, 'check_output', submit)
    assert launch('tupi') == '123'
    assert launch('tupi') == '123'
    assert len(submissions) == 1 and submissions[0][-2:] == ['1', 'full']
    full = results / 'project-full'
    assert not (full / 'runs').exists()
    assert (full / 'spec/contracts/a.yaml').exists()
    assert yaml.safe_load((full / 'full-e2.yaml').read_text())['run']['max_milestone_repairs'] == 6


def test_bootstrap_deadline_is_recoverable_but_network_timeout_is_not(tmp_path, monkeypatch):
    module = runpy.run_path(str(MODULE.with_name('b2-matrix.py')))
    execute = module['execute']
    progress = tmp_path / 'progress.json'
    progress.write_text('{"phase": "sentinel", "planned_timeout": false}')
    monkeypatch.setitem(execute.__globals__, 'PROGRESS', progress)

    def deadline():
        raise module['AllocationDeadline']('allocation ending')

    monkeypatch.setitem(execute.__globals__, 'main', deadline)
    assert execute() == 75
    assert json.loads(progress.read_text())['planned_timeout'] is True

    def network_failure():
        raise TimeoutError('inference HTTP request timed out')

    monkeypatch.setitem(execute.__globals__, 'main', network_failure)
    with pytest.raises(TimeoutError, match='HTTP'):
        execute()
