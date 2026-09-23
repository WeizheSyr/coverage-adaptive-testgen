import asyncio
import json
from dataclasses import asdict

import pytest

from adaptive_testgen.generation.engine import RunConfig, config_dict
from adaptive_testgen.runtime.formal import dispatch, file_hash, validate
from adaptive_testgen.schema import stable_hash


def fixture(tmp_path):
    root = tmp_path / 'sut'
    root.mkdir()
    (root / 'm.py').write_text('VALUE=1\n')
    config = config_dict(RunConfig(project_root=str(root), target_file='m.py', python='/fake/python', model_identity='gpt-6-luna:none'))
    rid = stable_hash(config)[:24]
    source = {'m.py': file_hash(root / 'm.py')}
    limits = {'usd': 200, 'calls': 10000, 'tokens': 100000000, 'wall_seconds': 2592000}
    from adaptive_testgen.runtime.budget import Prices
    prices = asdict(Prices())
    ledger = tmp_path / 'ledger.json'
    import time
    ledger.write_text(json.dumps({'limits': limits, 'prices': prices, 'signature': stable_hash({'limits': limits, 'prices': prices}),
                                 'requests': {}, 'started_at': time.time()}))
    campaign = tmp_path / 'campaign.json'
    campaign.write_text(json.dumps({'model': 'gpt-6-luna', 'ledger': str(ledger), 'max_usd': 200,
                                    'max_calls': 10000, 'max_tokens': 100000000, 'wall_seconds': 2592000}))
    runtime = {'commit': 'frozen', 'source_files': {'core': 'hash'}, 'dirty': False}
    receipt = tmp_path / 'preflight.json'
    receipt.write_text(json.dumps({'passed': True, 'runner_kind': 'engine', 'target_id': 'T',
                                  'environment_fingerprint': 'env', 'project_fingerprint': stable_hash(source),
                                  'runtime_commit': 'frozen', 'evidence_files': {str(root / 'm.py'): source['m.py']}}))
    rows = [{'run_id': rid, 'runner_kind': 'engine', 'target_id': 'T', 'config': config}]
    manifest = {'dry_run_only': False, 'method_lock_required': False, 'protocol_finalization_required': False,
                'campaign': str(campaign), 'expected_run_count': 1, 'runs': rows,
                'freeze': {'campaign_sha256': file_hash(campaign), 'ledger_path': str(ledger),
                           'ledger_limits': limits, 'prices': prices, 'runtime': runtime,
                           'model': {'model': 'gpt-6-luna', 'reasoning': 'none', 'max_output_tokens': 2048, 'generation': {'temperature': 0}, 'format_repair': {'temperature': 0.7, 'top_p': 0.95}, 'store': False, 'concurrency': 1, 'tpm': 200000, 'retries': 2},
                           'matrix_sha256': stable_hash(rows), 'projects': {str(root): source},
                           'environments': {'/fake/python': 'env'},
                           'preflights': {rid: {'path': str(receipt), 'sha256': file_hash(receipt)}}}}
    freeze_path = tmp_path / 'freeze.json'
    freeze_path.write_text(json.dumps(manifest.pop('freeze')))
    manifest['freeze_receipt'] = {'path': str(freeze_path), 'sha256': file_hash(freeze_path)}
    return manifest, campaign, runtime


def test_guard_before_reader_model_output(tmp_path):
    manifest = {'dry_run_only': True}
    calls = []
    with pytest.raises(ValueError, match='freeze'):
        validate(manifest, tmp_path / 'absent', runtime_reader=lambda: calls.append('read'))
    with pytest.raises(ValueError):
        asyncio.run(dispatch(manifest, tmp_path / 'absent', tmp_path / 'out', model_factory=lambda *a: calls.append('model')))
    assert not calls and not (tmp_path / 'out').exists()


def test_validation_readonly_and_campaign_source_env_checks(tmp_path):
    m, c, runtime = fixture(tmp_path)
    original = (tmp_path / 'ledger.json').read_bytes()
    kwargs = {'environment_reader': lambda p: 'env', 'runtime_reader': lambda: runtime}
    assert validate(m, c, **kwargs)['expected_count'] == 1
    assert (tmp_path / 'ledger.json').read_bytes() == original
    with pytest.raises(ValueError, match='campaign path'):
        validate(m, tmp_path / 'other', **kwargs)
    with pytest.raises(ValueError, match='environment'):
        validate(m, c, environment_reader=lambda p: 'changed', runtime_reader=lambda: runtime)
    (tmp_path / 'sut/m.py').write_text('VALUE=2\n')
    with pytest.raises(ValueError, match='source changed'):
        validate(m, c, **kwargs)


def test_order_shared_model_resume_and_incomplete_native(tmp_path):
    m, campaign, _ = fixture(tmp_path)
    config = m['runs'][0]['config']
    native = {'project_root': config['project_root'], 'source_dir': config['project_root'], 'python': '/fake/python'}
    m['runs'] = [{'run_id': 'e1', 'runner_kind': 'engine', 'config': config},
                 {'run_id': 'n1', 'runner_kind': 'native_coverup', 'config': native, 'native_project_files': {}},
                 {'run_id': 'e2', 'runner_kind': 'engine', 'config': config}]
    output = tmp_path / 'out'
    (output / 'n1').mkdir(parents=True)
    (output / 'n1' / 'interrupted.json').write_text('{}')
    (output / 'e1').mkdir()
    (output / 'e1/checkpoint.json').write_text('preserved')
    shared = object()
    calls = []
    class Engine:
        def __init__(self, config, model, path):
            assert model is shared
            self.path = path
        async def run(self):
            calls.append(self.path.name)
            if self.path.name == 'e1':
                assert (self.path / 'checkpoint.json').read_text() == 'preserved'
            return {'run_id': self.path.name}
    async def native_run(*args):
        raise AssertionError('Incomplete native must never rerun')
    result = asyncio.run(dispatch(m, campaign, output, validator=lambda *a: {},
                                  model_factory=lambda *a: shared, engine_factory=Engine, native_runner=native_run))
    assert calls == ['e1', 'e2']
    assert [r['run_id'] for r in result['tasks']] == ['e1', 'n1', 'e2']
    assert result['tasks'][1]['status'] == 'failed'
    assert 'resend forbidden' in result['tasks'][1]['error']
    assert result['complete']


def test_new_native_order_and_terminal_reuse_requires_receipt(tmp_path):
    from adaptive_testgen.baselines.coverup import UPSTREAM_COMMIT
    m, campaign, _ = fixture(tmp_path)
    cfg = {'project_root': m['runs'][0]['config']['project_root'], 'source_dir': m['runs'][0]['config']['project_root'], 'python': '/fake/python'}
    m['runs'] = [{'run_id': 'native', 'runner_kind': 'native_coverup', 'config': cfg, 'native_project_files': {}}]
    output = tmp_path / 'out'
    calls = []
    async def native(config, model, path):
        calls.append('native')
        path.mkdir()
        result = {'run_id': 'native', 'config': cfg, 'source_hashes': {}, 'upstream_commit': UPSTREAM_COMMIT}
        (path / 'adaptation-result.json').write_text(json.dumps(result))
        return result
    kwargs = {'validator': lambda *a: {}, 'model_factory': lambda *a: object(), 'native_runner': native}
    asyncio.run(dispatch(m, campaign, output, **kwargs))
    result = asyncio.run(dispatch(m, campaign, output, **kwargs))
    assert calls == ['native'] and result['tasks'][0]['reused_terminal_native']
    (output / 'native.dispatch.json').unlink()
    result = asyncio.run(dispatch(m, campaign, output, **kwargs))
    assert result['tasks'][0]['status'] == 'failed'
    assert calls == ['native']


def test_matrix_order_and_underlying_preflight_evidence_fail_closed(tmp_path):
    m, c, runtime = fixture(tmp_path)
    kwargs = {'environment_reader': lambda p: 'env', 'runtime_reader': lambda: runtime}
    m['runs'][0]['target_id'] = 'different'
    with pytest.raises(ValueError, match='matrix/order'):
        validate(m, c, **kwargs)
    m['runs'][0]['target_id'] = 'T'
    (tmp_path / 'preflight.json').write_text('{}')
    with pytest.raises(ValueError, match='receipt changed'):
        validate(m, c, **kwargs)


def test_live_model_not_created_for_changed_frozen_source(tmp_path):
    m, c, runtime = fixture(tmp_path)
    (tmp_path / 'sut/m.py').write_text('CHANGED=1')
    calls = []
    def checker(manifest, campaign):
        return validate(manifest, campaign, environment_reader=lambda p: 'env', runtime_reader=lambda: runtime)
    with pytest.raises(ValueError, match='source changed'):
        asyncio.run(dispatch(m, c, tmp_path / 'out', validator=checker,
                             model_factory=lambda *a: calls.append('model')))
    assert calls == [] and not (tmp_path / 'out').exists()


def test_successful_engine_native_master_interleaving(tmp_path):
    m, campaign, _ = fixture(tmp_path)
    cfg = m['runs'][0]['config']
    native_cfg = {'project_root': cfg['project_root'], 'source_dir': cfg['project_root'], 'python': '/fake/python'}
    m['runs'] = [{'run_id': 'engine-a', 'runner_kind': 'engine', 'config': cfg},
                 {'run_id': 'native-b', 'runner_kind': 'native_coverup', 'config': native_cfg},
                 {'run_id': 'engine-c', 'runner_kind': 'engine', 'config': cfg}]
    seen = []
    model = object()
    class Engine:
        def __init__(self, config, shared, output):
            assert shared is model
            self.output = output
        async def run(self):
            seen.append(self.output.name)
            return {'run_id': self.output.name}
    async def native(config, shared, output):
        assert shared is model
        seen.append(output.name)
        return {'run_id': output.name}
    result = asyncio.run(dispatch(m, campaign, tmp_path / 'out', validator=lambda *a: {},
                                  model_factory=lambda *a: model, engine_factory=Engine, native_runner=native))
    assert seen == ['engine-a', 'native-b', 'engine-c']
    assert all(t['status'] == 'terminal' for t in result['tasks'])


def test_old_temperature_only_freeze_rejected(tmp_path):
    m, c, runtime = fixture(tmp_path)
    freeze_path = tmp_path / 'freeze.json'
    freeze = json.loads(freeze_path.read_text())
    freeze['model'].pop('generation')
    freeze['model'].pop('format_repair')
    freeze['model']['temperature'] = 0
    freeze_path.write_text(json.dumps(freeze))
    m['freeze_receipt']['sha256'] = file_hash(freeze_path)
    with pytest.raises(ValueError, match='model settings'):
        validate(m, c, environment_reader=lambda p: 'env', runtime_reader=lambda: runtime)


def test_campaign_lock_and_binding_prevent_cross_output_duplicates(tmp_path):
    m, campaign, _ = fixture(tmp_path)
    seen = []
    entered = asyncio.Event()
    release = asyncio.Event()
    class Engine:
        def __init__(self, config, model, output):
            self.output = output
        async def run(self):
            seen.append(self.output.name)
            entered.set()
            await release.wait()
            return {'run_id': self.output.name}
    kwargs = {'validator': lambda *a: {}, 'model_factory': lambda *a: object(), 'engine_factory': Engine}
    async def scenario():
        first = asyncio.create_task(dispatch(m, campaign, tmp_path / 'one', **kwargs))
        await entered.wait()
        with pytest.raises(BlockingIOError):
            await dispatch(m, campaign, tmp_path / 'two', **kwargs)
        assert not (tmp_path / 'two').exists()
        release.set()
        await first
        with pytest.raises(ValueError, match='already bound'):
            await dispatch(m, campaign, tmp_path / 'two', **kwargs)
        assert not (tmp_path / 'two').exists()
    asyncio.run(scenario())
    assert len(seen) == 1


@pytest.mark.parametrize('filename', ['analysis.json', 'protocol.json'])
def test_freeze_evidence_hashes_rechecked(tmp_path, filename):
    m, c, runtime = fixture(tmp_path)
    evidence = tmp_path / filename
    evidence.write_text('{"frozen":true}')
    freeze_path = tmp_path / 'freeze.json'
    freeze = json.loads(freeze_path.read_text())
    freeze['evidence_files'] = {str(evidence): file_hash(evidence)}
    freeze_path.write_text(json.dumps(freeze))
    m['freeze_receipt']['sha256'] = file_hash(freeze_path)
    kwargs = {'environment_reader': lambda p: 'env', 'runtime_reader': lambda: runtime}
    assert validate(m, c, **kwargs)['expected_count'] == 1
    evidence.write_text('{"changed":true}')
    with pytest.raises(ValueError, match='analysis/protocol evidence changed'):
        validate(m, c, **kwargs)


def test_present_empty_freeze_evidence_rejected(tmp_path):
    m, c, runtime = fixture(tmp_path)
    freeze_path = tmp_path / 'freeze.json'
    freeze = json.loads(freeze_path.read_text())
    freeze['evidence_files'] = {}
    freeze_path.write_text(json.dumps(freeze))
    m['freeze_receipt']['sha256'] = file_hash(freeze_path)
    with pytest.raises(ValueError, match='nonempty mapping'):
        validate(m, c, environment_reader=lambda p: 'env', runtime_reader=lambda: runtime)
