"""Prepare a separate benchmark revision and isolated diagnostic runs; never change r1."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'projects/amazon-mvp'
DEST = ROOT / 'pcad/results/b2/project'
VARIED = 'sf.features.home.catalog-mock.varied'
TEST = 'tests/apps/storefront/test/home-catalog.varied.new.spec.ts'


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def seed_state(source, destination, target=None):
    """Carry dependency code, but no target answers, attempts or milestone claims."""
    assert not destination.exists(), f'Run already exists: {destination}'
    data = json.loads((source / 'state/status.json').read_text())
    units = {uid: copy.deepcopy(value) for uid, value in data['units'].items()
             if value['status'] in {'done', 'provided'} and uid != target}
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f'.{destination.name}-seed-', dir=destination.parent))
    write_json(stage / 'state/status.json', {'units': units, 'milestones': {}})
    accepted = stage / 'state/accepted'
    accepted.mkdir()
    for uid, value in units.items():
        if value['status'] == 'done':
            shutil.copyfile(source / f'state/accepted/{uid}.txt', accepted / f'{uid}.txt')
    stage.rename(destination)


def prepare():
    assert not DEST.exists(), 'b2 already exists; do not overwrite experiments'
    DEST.mkdir(parents=True)
    for rel in ('spec', 'tests', 'tools', 'prompts'):
        if (BASE / rel).exists():
            shutil.copytree(BASE / rel, DEST / rel)
    for rel in ('harness.yaml', 'harness.replay.yaml'):
        shutil.copyfile(BASE / rel, DEST / rel)
    (DEST / TEST).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / 'pcad/b2-varied.spec.ts', DEST / TEST)
    contract = DEST / 'spec/contracts/apps/storefront/src/features/home/catalog-mock.yaml'
    data = yaml.safe_load(contract.read_text(encoding='utf-8'))
    next(u for u in data['units'] if u['id'] == VARIED)['tests'] = [TEST]
    contract.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding='utf-8')
    (DEST / 'runs').mkdir()
    ids = json.loads((ROOT / 'pcad/amazon-mvp-r1-failures.json').read_text(encoding='utf-8'))['units']
    write_json(DEST / 'panel.json', [u['id'] for u in ids])
    shutil.copyfile(BASE / 'runs/replay-responses.yaml', DEST / 'runs/replay-responses.yaml')
    golden = yaml.safe_load((BASE / 'harness.pcad-replay.yaml').read_text())
    golden['run_name'] = 'b2-golden'
    (DEST / 'golden.yaml').write_text(yaml.safe_dump(golden, sort_keys=False))
    base_config = yaml.safe_load((BASE / 'harness.pcad-full.yaml').read_text())
    for arm in ('e0', 'e1', 'e2', 'e3', 'sentinel'):
        config = copy.deepcopy(base_config)
        config['run_name'] = f'b2-{arm}'
        config['run']['max_milestone_repairs'] = 0
        if arm == 'e1':
            config['budget']['max_error_tokens'] = 2800
        if arm == 'e2':
            config['model']['model'] = 'qwen2.5-coder:14b'
        (DEST / f'{arm}.yaml').write_text(yaml.safe_dump(config, sort_keys=False))
    e3 = DEST.with_name('project-e3')
    shutil.copytree(DEST, e3, ignore=shutil.ignore_patterns('runs'))
    for rel, uid in (
        ('apps/api/src/modules/reviews/review-rules.yaml', 'api.reviews.review-rules.summarize'),
        ('apps/storefront/src/features/cart/cart-client.yaml', 'sf.features.cart.cart-client.cartClient'),
    ):
        file = e3 / 'spec/contracts' / rel
        spec = yaml.safe_load(file.read_text(encoding='utf-8'))
        next(u for u in spec['units'] if u['id'] == uid)['max_output_tokens'] = 1024
        file.write_text(yaml.safe_dump(spec, sort_keys=False, allow_unicode=True), encoding='utf-8')
    baseline = BASE / 'runs/pcad-qwen25-7b-r1'
    write_json(DEST.parent / 'manifest.json', {
        'revision': 'b2', 'baseline': str(baseline), 'new_test': TEST,
        'original_commit': '44e776b', 'context_window': 32768,
        'baseline_hashes': {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest()
                            for f in [baseline / 'state/status.json', baseline / 'report.json']},
        'bundle_hashes': {str(f.relative_to(DEST)): hashlib.sha256(f.read_bytes()).hexdigest()
                          for folder in ('spec', 'tests') for f in sorted((DEST / folder).rglob('*')) if f.is_file()},
    })
    print(DEST)


def snapshot(run_name, source_name, target=None):
    assert run_name.startswith('b2-') and '/' not in run_name and '\\' not in run_name
    assert source_name == 'r1' or (source_name.startswith('b2-') and '/' not in source_name and '\\' not in source_name)
    source = BASE / 'runs/pcad-qwen25-7b-r1' if source_name == 'r1' else DEST / 'runs' / source_name
    destination = DEST / 'runs' / run_name
    seed_state(source, destination, target)
    print(destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('prepare')
    snap = sub.add_parser('snapshot')
    snap.add_argument('run_name')
    snap.add_argument('source_name')
    snap.add_argument('--target')
    args = parser.parse_args()
    if args.command == 'prepare':
        prepare()
    else:
        snapshot(args.run_name, args.source_name, args.target)
