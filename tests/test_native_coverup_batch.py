"""Offline native batching: shared model, bounded concurrency and no silent restarts."""
import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location('native_batch', Path(__file__).parents[1] / 'scripts/run-native-coverup-batch.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def manifest(tmp_path):
    cases = []
    for m in range(6):
        for r in range(5):
            rid = f'case-{m}-{r}'
            cases.append({'run_id': rid, 'repeat': r, 'target_file': f'm{m}.py',
                          'output': str(tmp_path / rid), 'config': {
                              'project_root': f'/source/{m}', 'module_files': [f'm{m}.py'],
                              'repeat': r, 'passes': 3, 'max_concurrency': 1, 'timeout': 1800,
                              'max_usd': .25, 'max_calls': 28, 'max_tokens': 250000}})
    return {'schema_version': 1, 'scope': 'development', 'output_root': str(tmp_path), 'cases': cases,
            'scheduling': {'concurrency': 4, 'rpm': 60, 'tpm': 200000,
                           'policy': 'asyncio_lock_fifo_tpm_acquisition_v1'},
            'model': {'name': 'gpt-6-luna', 'reasoning': 'none', 'max_output_tokens': 2048}}


def test_manifest_rejects_repeat_substitution_budget_changes_and_existing_native_output(tmp_path):
    data = manifest(tmp_path)
    module.validate_shape(data)
    data['cases'][0]['repeat'] = 1
    with pytest.raises(ValueError, match='six modules'):
        module.validate_shape(data)
    data['cases'][0]['repeat'] = 0
    data['cases'][0]['config']['max_calls'] = 29
    with pytest.raises(ValueError, match='caps'):
        module.validate_shape(data)
    data['cases'][0]['config']['max_calls'] = 28
    Path(data['cases'][0]['output']).mkdir()
    with pytest.raises(FileExistsError, match='cannot resume'):
        module.validate_shape(data)


async def test_all_cases_share_one_model_four_workers_and_budget_stops_keep_native_artifacts(tmp_path):
    cases = manifest(tmp_path)['cases'][:6]
    shared = object()
    started = []
    release = asyncio.Event()
    four = asyncio.Event()

    async def runner(config, model, output):
        assert model is shared
        assert isinstance(config.module_files, tuple)
        started.append(output.name)
        if len(started) == 4:
            four.set()
        await release.wait()
        return {'run_id': output.name, 'completed': False, 'stop_reason': 'worker_stopped'}

    snapshots = []
    task = asyncio.create_task(module.run_cases(cases, shared, SimpleNamespace, runner,
                                                lambda rows: snapshots.append([r.copy() for r in rows])))
    await asyncio.wait_for(four.wait(), 1)
    await asyncio.sleep(0)
    assert len(started) == 4
    release.set()
    rows = await task
    assert len(rows) == len(started) == 6
    assert all(r['status'] == 'completed' and not r['native_completed'] for r in rows)
    assert snapshots[-1] == rows


async def test_case_failure_is_retained_and_other_declared_cases_continue(tmp_path):
    cases = manifest(tmp_path)['cases'][:3]

    async def runner(config, model, output):
        if config.repeat == 1:
            raise RuntimeError('do not persist sensitive provider prose')
        return {'run_id': output.name, 'completed': True, 'stop_reason': 'complete'}

    rows = await module.run_cases(cases, object(), SimpleNamespace, runner, lambda _: None)
    assert [r['status'] for r in rows] == ['completed', 'failed', 'completed']
    assert rows[1]['error_type'] == 'RuntimeError' and 'error' not in rows[1]


async def test_cancellation_records_active_and_queued_cases_without_restart(tmp_path):
    cases = manifest(tmp_path)['cases'][:6]
    ready = asyncio.Event()
    snapshots = []

    async def runner(*_):
        ready.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(module.run_cases(cases, object(), SimpleNamespace, runner,
                                                lambda rows: snapshots.append([r.copy() for r in rows])))
    await ready.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert len(snapshots[-1]) == 6
    assert all(row['status'] == 'cancelled' for row in snapshots[-1])


def test_reference_rejects_wrong_strategy_repeat_source_environment_and_caps(tmp_path):
    import copy
    case = manifest(tmp_path)['cases'][0]
    case.update(adaptive_run_id='adaptive-id', source_hashes={'m0.py': 'source'},
                canonical_environment_fingerprint='env', canonical_python='/env/python')
    evaluator = {'commit': 'frozen'}
    result = {'run_id': 'adaptive-id', 'config': {
        'strategy': 'adaptive', 'repeat': 0, 'target_file': 'm0.py', 'project_root': '/source/0',
        'python': '/env/python', 'max_calls': 28, 'max_tokens': 250000, 'max_usd': .25, 'wall_seconds': 1800},
        'fingerprints': {'generator': evaluator, 'environment': 'env', 'project': {'m0.py': 'source'}}}
    module.validate_reference(case, result, evaluator, {'m0.py': 'source'})
    for key, value in [('strategy', 'full'), ('repeat', 1), ('max_calls', 12)]:
        changed = copy.deepcopy(result)
        changed['config'][key] = value
        with pytest.raises(ValueError):
            module.validate_reference(case, changed, evaluator, {'m0.py': 'source'})
    for key, value in [('environment', 'different'), ('project', {'m0.py': 'changed'}), ('project', {}), ('project', {'m0.py': 'source', 'extra.py': 'extra'})]:
        changed = copy.deepcopy(result)
        changed['fingerprints'][key] = value
        with pytest.raises(ValueError):
            module.validate_reference(case, changed, evaluator, {'m0.py': 'source'})
