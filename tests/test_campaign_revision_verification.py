"""A new administrative ceiling never makes a fresh or rewritten ledger valid."""
import importlib.util
import json
from pathlib import Path

import pytest

from adaptive_testgen.runtime.campaign import load_campaign
from adaptive_testgen.schema import Usage


def script(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parents[1] / 'scripts' / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


migrate = script('migrate-campaign-limits.py').migrate
verify = script('verify-campaign-limit-revision.py').verify


@pytest.fixture
def revision(tmp_path):
    old = tmp_path / 'original.json'
    old.write_text(json.dumps({'model': 'gpt-6-luna', 'max_usd': 200, 'max_calls': 10,
                              'max_tokens': 100000, 'wall_seconds': 2592000, 'ledger': 'ledger.json'}))
    ledger = load_campaign(old)
    ledger.configure_run('old', max_usd=.1, max_calls=5, max_tokens=10000, wall_seconds=1800)
    first = ledger.reserve(100, 100, purpose='test', run_id='old')
    ledger.settle(first, Usage(90, 20))
    ledger.reserve(100, 100, purpose='unknown', run_id='old')
    ledger.recover_run('old')
    new = tmp_path / 'revised.json'
    receipt = tmp_path / 'receipt'
    migrate(old, new, receipt, calls=20, tokens=200000, apply=True)
    return old, new, ledger.path, receipt


def rewrite(path, change):
    value = json.loads(path.read_text())
    change(value)
    path.write_text(json.dumps(value))


def test_preserved_history_and_subsequent_new_spending(revision):
    old, new, path, _ = revision
    assert verify(new, old)['preserved_requests'] == 2
    ledger = load_campaign(new)
    ledger.configure_run('new', max_usd=.1, max_calls=5, max_tokens=10000, wall_seconds=1800)
    key = ledger.reserve(20, 20, purpose='new', run_id='new')
    ledger.settle(key, Usage(15, 10))
    before = path.read_bytes()
    report = verify(new, old)
    assert report['verified'] and report['live_totals']['calls'] == 3
    assert report['live_totals']['unknown_calls'] == 1 and path.read_bytes() == before
    assert str(path) not in report['evidence_files']
    assert report['live_ledger_observation']['path'] == str(path)


@pytest.mark.parametrize('kind', ['request', 'unknown', 'run', 'start', 'prices', 'limits'])
def test_live_history_tampering_rejected(revision, kind):
    old, new, path, _ = revision

    def change(data):
        if kind in {'request', 'unknown'}:
            row = next(r for r in data['requests'].values()
                       if r['status'] == ('completed' if kind == 'request' else 'unknown'))
            row['reserved_usd'] = 0
        elif kind == 'run':
            data['runs']['old']['limits']['calls'] += 1
        elif kind == 'start':
            data['started_at'] += 100
        elif kind == 'prices':
            data['prices']['model'] = 'other'
        else:
            data['limits']['usd'] = 201
    rewrite(path, change)
    with pytest.raises(ValueError):
        verify(new, old)


def test_wrong_authorized_predecessor_rejected(revision, tmp_path):
    old, new, _, _ = revision
    substitute = tmp_path / 'substitute.json'
    substitute.write_bytes(old.read_bytes())
    with pytest.raises(ValueError, match='predecessor'):
        verify(new, substitute)


@pytest.mark.parametrize('kind', ['before', 'after', 'applied'])
def test_incomplete_or_changed_migration_evidence_rejected(revision, kind):
    old, new, _, receipt = revision
    if kind == 'before':
        rewrite(receipt / 'ledger-before.json', lambda d: d.update(started_at=0))
    elif kind == 'after':
        rewrite(receipt / 'completed.json', lambda d: d.update(after_ledger_sha256='0' * 64))
    else:
        rewrite(receipt / 'completed.json', lambda d: d.update(applied=False))
    with pytest.raises(ValueError):
        verify(new, old)
