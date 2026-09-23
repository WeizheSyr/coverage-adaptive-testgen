"""Formal launcher guards and fixed mixed scheduling contract, without providers."""
import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('formal_launch', Path(__file__).parents[1]/'scripts/run-formal-paired.py')
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)


def contract():
    runtime = {'commit': 'a'*40, 'dirty': False, 'source_files': {f'src/{i}.py': str(i) for i in range(49)}}
    manifest = {'scope': 'formal', 'dry_run_only': False, 'runtime': runtime,
                'model': {'name': 'gpt-6-luna', 'reasoning': 'none', 'max_output_tokens': 2048},
                'scheduling': {'concurrency': 4, 'rpm': 60, 'tpm': 200000,
                               'policy': 'asyncio_lock_fifo_tpm_acquisition_v1'}}
    seal = {'status': 'sealed', 'runtime': runtime}
    expected = {'identity_complete': True, 'expected_run_count': 648, 'engine_run_count': 576,
                'native_run_count': 72, 'sum_call_ceilings': 7776, 'sum_token_ceilings': 81000000,
                'sum_usd_ceilings': 97.2, 'runs': [{'run_id': str(i)} for i in range(648)]}
    return manifest, seal, expected


def test_manifest_complete_guarded_contract():
    launch.validate_manifest(*contract())


@pytest.mark.parametrize('kind', ['guard', 'hold', 'scope', 'seal', 'runtime', 'identity', 'size',
                                 'duplicate', 'caps', 'model', 'quota'])
def test_formal_contract_rejects_incomplete_or_altered(kind):
    manifest, seal, expected = contract()
    if kind == 'guard':
        manifest['dry_run_only'] = True
    elif kind == 'hold':
        manifest['launch_hold_reasons'] = ['pending']
    elif kind == 'scope':
        manifest['scope'] = 'development'
    elif kind == 'seal':
        seal['status'] = 'pending'
    elif kind == 'runtime':
        seal['runtime'] = {}
    elif kind == 'identity':
        expected['identity_complete'] = False
    elif kind == 'size':
        expected['runs'].pop()
    elif kind == 'duplicate':
        expected['runs'][0] = expected['runs'][1]
    elif kind == 'caps':
        expected['sum_token_ceilings'] -= 1
    elif kind == 'model':
        manifest['model']['max_output_tokens'] = 4096
    else:
        manifest['scheduling']['tpm'] = 800000
    with pytest.raises(ValueError):
        launch.validate_manifest(manifest, seal, expected)


def test_exact_reconstruction_includes_controls_not_only_counts():
    rebuilt = {'runs': [{'run_id': 'one'}], 'controls': [{'analysis': 'history', 'control_run_id': 'reset'}],
               'native_pairs': [], 'source_inventory': {'target': {'file': 'hash'}}}
    expected = copy.deepcopy(rebuilt) | {'provenance': {}}
    launch.verify_rebuilt_matrix(expected, rebuilt)
    expected['controls'][0]['control_run_id'] = 'core_branch_focus'
    with pytest.raises(ValueError, match='control graph'):
        launch.verify_rebuilt_matrix(expected, rebuilt)


def test_method_requires_all_49_files_identical_but_allows_new_script_commit():
    runtime = contract()[0]['runtime']
    fresh = copy.deepcopy(runtime)
    fresh['commit'] = 'b'*40
    launch.verify_method_source(runtime, fresh)
    fresh['source_files']['src/0.py'] = 'changed'
    with pytest.raises(ValueError, match='source differs'):
        launch.verify_method_source(runtime, fresh)
    fresh['source_files'] = {}
    with pytest.raises(ValueError):
        launch.verify_method_source(runtime, fresh)


def test_both_batch_locks_held_through_run_and_release_on_error(tmp_path, monkeypatch):
    import fcntl
    ledger = tmp_path/'ledger.json'
    ledger.write_text('{}')
    manifest = tmp_path/'manifest.json'
    manifest.write_text(json.dumps({'canonical_ledger': str(ledger)}))
    seal = tmp_path/'seal.json'
    seal.write_text(json.dumps({'manifest': {'path': str(manifest), 'sha256': launch.file_hash(manifest)}}))
    monkeypatch.setattr(sys, 'argv', ['launch', '--seal', str(seal), '--receipt', str(tmp_path/'receipt'), '--check-only'])
    locks = [ledger.with_name(ledger.name+'.paired-launch.lock'), ledger.with_suffix('.formal-dispatch.lock')]
    def fake(args, locked):
        assert args.check_only and locked == ledger
        for path in locks:
            with path.open('a') as competing:
                with pytest.raises(BlockingIOError):
                    fcntl.flock(competing, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raise ValueError('offline exit')
    monkeypatch.setattr(launch, 'run', fake)
    with pytest.raises(ValueError, match='offline exit'):
        launch.main()
    for path in locks:
        with path.open('a') as released:
            fcntl.flock(released, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert not (tmp_path/'receipt').exists()


def test_changed_manifest_ref_fails_before_run(tmp_path, monkeypatch):
    manifest = tmp_path/'manifest.json'
    manifest.write_text('{}')
    seal = tmp_path/'seal.json'
    seal.write_text(json.dumps({'manifest': {'path': str(manifest), 'sha256': 'wrong'}}))
    monkeypatch.setattr(sys, 'argv', ['launch', '--seal', str(seal), '--receipt', str(tmp_path/'receipt')])
    monkeypatch.setattr(launch, 'run', lambda *args: pytest.fail('must not dispatch'))
    with pytest.raises(ValueError, match='Changed reference'):
        launch.main()
