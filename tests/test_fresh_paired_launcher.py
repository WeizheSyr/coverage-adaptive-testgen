"""Fresh mixed launch validation and single-model scheduling without API access."""
import asyncio
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('fresh_launch', Path(__file__).parents[1]/'scripts/run-fresh-paired-validation.py')
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)


def fixture():
    common = {'dry_run_only': False, 'runtime': {'commit': 'test'}, 'canonical_ledger': '/tmp/canonical',
              'model': {'name': 'gpt-6-luna', 'reasoning': 'none', 'max_output_tokens': 2048},
              'scheduling': {'concurrency': 4, 'rpm': 60, 'tpm': 200000,
                             'policy': 'asyncio_lock_fifo_tpm_acquisition_v1'}}
    manifest = dict(common, design={'path': 'design', 'sha256': 'd'},
                    native_protocol={'path': 'native', 'sha256': 'n'})
    adaptive = dict(common, design=manifest['design'], native_protocol=manifest['native_protocol'],
                    comparison_policy={'path': 'policy', 'sha256': 'p'}, runs=[], ordered_run_ids=[])
    native = dict(common, design=manifest['design'], comparison_policy=adaptive['comparison_policy'],
                  cases=[], output_root='/tmp/native')
    design = {'scope': 'validation', 'mode': 'fresh_paired_validation', 'repeat_ids': list(range(5)),
              'modules': [], 'pairs': [], 'ordered_tasks': []}
    configs = {}
    for m in range(3):
        root, module = f'/project/{m}', f'm{m}'
        design['modules'].append({'module_id': module, 'project_root': root, 'target_file': 'm.py',
                                  'canonical_python': '/python', 'canonical_environment_fingerprint': 'env'})
        for repeat in range(5):
            rid, nid = f'a{m}{repeat}', f'n{m}{repeat}'
            config = {'project_root': root, 'target_file': 'm.py', 'repeat': repeat, 'python': '/python',
                      'strategy': 'adaptive', 'qualname': None, 'history': 'reset', 'dependencies': 'prefetch',
                      'support_policy': 'shared_full', 'criterion_policy': 'branch_focus',
                      'format_repair_policy': 'compact_on_truncation', 'model_identity': 'gpt-6-luna:none',
                      'max_rounds': 20, 'max_stagnation': 5, 'max_calls': 28, 'max_tokens': 250000,
                      'max_usd': .25, 'wall_seconds': 1800}
            configs[rid] = config
            adaptive['runs'].append(config)
            adaptive['ordered_run_ids'].append(rid)
            native['cases'].append({'run_id': nid, 'adaptive_run_id': rid, 'adaptive_config': dict(config),
                                    'repeat': repeat, 'target_file': 'm.py', 'canonical_python': '/python',
                                    'canonical_environment_fingerprint': 'env', 'output': '/tmp/native/'+nid,
                                    'config': {'project_root': root, 'repeat': repeat, 'module_files': ['m.py'],
                                               'passes': 3, 'max_concurrency': 1, 'timeout': 1800,
                                               'max_calls': 28, 'max_tokens': 250000, 'max_usd': .25}})
            design['pairs'].append({'module_id': module, 'repeat': repeat,
                                    'adaptive_run_id': rid, 'native_run_id': nid})
            design['ordered_tasks'].extend([{'arm': 'adaptive', 'run_id': rid}, {'arm': 'native', 'run_id': nid}])
    return manifest, design, adaptive, native, configs


def test_complete_fresh_shape():
    launch.validate_shape(*fixture())


@pytest.mark.parametrize('mutation', ['guard', 'old_result', 'delta', 'repeat', 'missing', 'duplicate',
                                      'runtime', 'quota', 'ledger', 'output', 'policy', 'environment'])
def test_contract_failures(mutation):
    manifest, design, adaptive, native, configs = fixture()
    if mutation == 'guard':
        native['dry_run_only'] = True
    elif mutation == 'old_result':
        native['cases'][0]['adaptive_result'] = {'path': 'old'}
    elif mutation == 'delta':
        native['cases'][0]['adaptive_config']['max_calls'] = 29
    elif mutation == 'repeat':
        design['pairs'][0]['repeat'] = 9
    elif mutation == 'missing':
        design['ordered_tasks'].pop()
    elif mutation == 'duplicate':
        design['ordered_tasks'][-1] = design['ordered_tasks'][0]
    elif mutation == 'runtime':
        native['runtime'] = {'commit': 'old'}
    elif mutation == 'quota':
        native['scheduling'] = dict(native['scheduling'], tpm=800000)
    elif mutation == 'ledger':
        native['canonical_ledger'] = '/tmp/other'
    elif mutation == 'environment':
        native['cases'][0]['canonical_environment_fingerprint'] = 'wrong'
    elif mutation == 'output':
        native['cases'][0]['output'] = '/tmp/other'
    else:
        adaptive['comparison_policy'] = {'path': 'other'}
    with pytest.raises(ValueError):
        launch.validate_shape(manifest, design, adaptive, native, configs)


def test_shared_model_mixed_case_limit_and_failure_population():
    async def exercise():
        model = object()
        active = peak = 0
        called = []
        tasks = [{'arm': 'adaptive' if i % 2 else 'native', 'run_id': str(i)} for i in range(12)]
        async def runner(rid, shared):
            nonlocal active, peak
            assert shared is model
            called.append(rid)
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(.001)
            active -= 1
            if rid == '3':
                raise RuntimeError('synthetic')
            return {'run_id': rid}
        rows = await launch.run_mixed(tasks, model, runner, runner, lambda rows: None)
        assert peak == 4 and len(called) == 12
        assert rows[3]['status'] == 'failed' and rows[3]['error_type'] == 'RuntimeError'
        assert sum(r['status'] == 'completed' for r in rows) == 11
        assert [r['run_id'] for r in rows] == [t['run_id'] for t in tasks]
    asyncio.run(exercise())


def test_cancel_marks_active_and_queued_without_starting_more():
    async def exercise():
        started = []
        snapshot = []
        async def runner(rid, model):
            started.append(rid)
            await asyncio.Event().wait()
        def write(rows):
            snapshot[:] = [dict(r) for r in rows]
        tasks = [{'arm': 'adaptive', 'run_id': str(i)} for i in range(8)]
        task = asyncio.create_task(launch.run_mixed(tasks, object(), runner, runner, write))
        await asyncio.sleep(.001)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert len(started) == 4
        assert len(snapshot) == 8 and all(r['status'] == 'cancelled' for r in snapshot)
    asyncio.run(exercise())


def test_canonical_lock_spans_checks_and_releases_on_failure(tmp_path, monkeypatch):
    import fcntl
    import json
    import sys
    ledger = tmp_path/'ledger.json'
    ledger.write_text('{}')
    manifest = tmp_path/'manifest.json'
    manifest.write_text(json.dumps({'canonical_ledger': str(ledger)}))
    monkeypatch.setattr(sys, 'argv', ['launch', '--manifest', str(manifest), '--analysis-freeze',
                                    str(tmp_path/'freeze'), '--receipt', str(tmp_path/'receipt'), '--check-only'])
    def checked(args, locked):
        assert args.check_only and locked == ledger
        with ledger.with_name(ledger.name+'.paired-launch.lock').open('a') as competing:
            with pytest.raises(BlockingIOError):
                fcntl.flock(competing, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raise ValueError('offline stop')
    monkeypatch.setattr(launch, 'run', checked)
    with pytest.raises(ValueError, match='offline stop'):
        launch.main()
    with ledger.with_name(ledger.name+'.paired-launch.lock').open('a') as released:
        fcntl.flock(released, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert not (tmp_path/'receipt').exists()


def test_real_guarded_design_canonical_ids_and_pair_shape():
    import json

    from adaptive_testgen.generation.engine import RunConfig, config_dict
    root = Path(__file__).parents[1]
    adaptive = json.loads((root/'configs/fresh-paired-validation-v1-adaptive.json').read_text())
    native = json.loads((root/'configs/fresh-paired-validation-v1-native.json').read_text())
    design = json.loads((root/'configs/fresh-paired-validation-v1-design.json').read_text())
    from adaptive_testgen.baselines.coverup import UPSTREAM_COMMIT
    for case in native['cases']:
        identity = 'coverup-' + launch.digest({'config': case['config'],
                    'source': case['source_hashes'], 'upstream': UPSTREAM_COMMIT})[:24]
        assert identity == case['run_id']
    manifest = dict(adaptive)
    configs = {launch.digest(config_dict(RunConfig(**c)))[:24]: config_dict(RunConfig(**c))
               for c in adaptive['runs']}
    # Exercise the guard independently of the real experiment's launch state.
    for obj in (manifest, adaptive, native):
        obj['dry_run_only'] = True
    with pytest.raises(ValueError, match='guarded'):
        launch.validate_shape(manifest, design, adaptive, native, configs)
    for obj in (manifest, adaptive, native):
        obj['dry_run_only'] = False
        obj['launch_hold_reasons'] = []
    launch.validate_shape(manifest, design, adaptive, native, configs)
