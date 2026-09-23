"""Offline ablation launch guards; no provider or subprocess generation."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location('ablation_launcher', ROOT/'scripts/run-prompt-only-ablation.py')
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)


def contract():
    protocol = json.loads((ROOT/'configs/code-elimination-ablation-v1.json').read_text())
    design = json.loads((ROOT/'configs/code-elimination-ablation-v1-design.json').read_text())
    protocol.update(dry_run_only=False, launch_hold_reasons=[], runtime={'commit': 'test'})
    proof = {'passed': True, 'runtime': protocol['runtime'],
             'ordered_run_ids': protocol['ordered_run_ids'], 'runs_sha256': launch.digest(protocol['runs'])}
    return protocol, proof, design


def test_real_sixty_design_and_canonical_ids():
    from adaptive_testgen.generation.engine import RunConfig, config_dict
    protocol, proof, design = contract()
    ids = [launch.digest(config_dict(RunConfig(**c)))[:24] for c in protocol['runs']]
    launch.validate_contract(protocol, proof, design, ids)


@pytest.mark.parametrize('change', ['guard', 'hold', 'proof', 'order', 'duplicate', 'missing_pair',
                                  'repeat', 'other_delta', 'wrong_arm', 'budget', 'schedule'])
def test_rejects_changed_contract(change):
    protocol, proof, design = contract()
    ids = list(protocol['ordered_run_ids'])
    if change == 'guard':
        protocol['dry_run_only'] = True
    elif change == 'hold':
        protocol['launch_hold_reasons'] = ['pending']
    elif change == 'proof':
        proof['runs_sha256'] = 'stale'
    elif change == 'order':
        protocol['ordered_run_ids'] = ids[::-1]
    elif change == 'duplicate':
        ids[1] = ids[0]
    elif change == 'missing_pair':
        design['pairs'].pop()
    elif change == 'repeat':
        design['pairs'][0]['repeat'] = 8
    elif change == 'other_delta':
        protocol['runs'][0]['max_calls'] = 29
        proof['runs_sha256'] = launch.digest(protocol['runs'])
    elif change == 'wrong_arm':
        protocol['runs'][0]['source_presentation'] = 'reconstruct'
        proof['runs_sha256'] = launch.digest(protocol['runs'])
    elif change == 'budget':
        for row in protocol['runs']:
            row['max_calls'] = 29
        proof['runs_sha256'] = launch.digest(protocol['runs'])
    else:
        protocol['scheduling']['concurrency'] = 8
    with pytest.raises(ValueError):
        launch.validate_contract(protocol, proof, design, ids)


def test_shared_helpers_are_identical():
    assert launch.validate_budget is launch._common.validate_budget
    assert launch.verify_hashes is launch._common.verify_hashes


def test_lock_covers_entire_run_and_releases_after_failure(tmp_path, monkeypatch):
    import fcntl
    ledger = tmp_path/'ledger.json'
    ledger.write_text('{}')
    protocol = tmp_path/'protocol.json'
    protocol.write_text(json.dumps({'canonical_ledger': str(ledger)}))
    monkeypatch.setattr(sys, 'argv', ['launcher', '--protocol', str(protocol), '--analysis-freeze',
                                    str(tmp_path/'freeze'), '--receipt-dir', str(tmp_path/'receipt'), '--check-only'])
    def fake_run(args, locked):
        assert args.check_only and locked == ledger
        with ledger.with_name('ledger.json.paired-launch.lock').open('a') as other:
            with pytest.raises(BlockingIOError):
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raise ValueError('stop before API')
    monkeypatch.setattr(launch, 'run', fake_run)
    with pytest.raises(ValueError, match='stop before API'):
        launch.main()
    with ledger.with_name('ledger.json.paired-launch.lock').open('a') as other:
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert not (tmp_path/'receipt').exists()
