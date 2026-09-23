"""Offline stage wiring, terminal guards and bounded canonical replay orchestration."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('formal_orchestrator', Path(__file__).parents[1]/'scripts/analyze-formal-paired.py')
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)


def plans(tmp_path):
    return {'schema_version': 1, 'scope': 'formal648_offline', 'runtime_path': str(tmp_path/'runtime'),
            'runtime': {'commit': 'a'*40}, 'audit_dir': str(tmp_path/'audits'),
            'expected': {'path': str(tmp_path/'expected.json'), 'sha256': 'e'},
            'core_branch_protocol': {'path': str(tmp_path/'core.json'), 'sha256': 'p'},
            'core_branch_design': {'path': str(tmp_path/'design.json'), 'sha256': 'd'},
            'engine_results_root': str(tmp_path/'engine')}


def test_terminal_exact_all648_and_order():
    expected = {'runs': [{'runner_kind': 'native_coverup' if i < 72 else 'engine', 'run_id': str(i)} for i in range(648)]}
    rows = [{'arm': 'native' if i < 72 else 'adaptive', 'run_id': str(i), 'status': 'completed'} for i in range(648)]
    pipeline.validate_terminal(expected, rows, {'exit_code': 0})
    rows[-1]['status'] = 'failed'
    pipeline.validate_terminal(expected, rows, {'exit_code': 1})
    with pytest.raises(ValueError, match='population'):
        pipeline.validate_terminal(expected, rows[:-1], {'exit_code': 1})
    rows[-1]['status'] = 'running'
    with pytest.raises(ValueError, match='nonterminal'):
        pipeline.validate_terminal(expected, rows, {'exit_code': 1})
    with pytest.raises(ValueError, match='population'):
        pipeline.validate_terminal(expected, rows[::-1], {'exit_code': 1})


def test_stage_commands_normalizer_bundle_rows_and_core_explicit_refs(tmp_path):
    plan = plans(tmp_path)
    commands = pipeline.stage_commands(plan, tmp_path/'analysis')
    assert len(commands) == 7 and len({s['output'] for s in commands}) == 7
    assert commands[0]['command'][1].endswith('normalize-formal-engine-results.py')
    assert '--manifest' in commands[0]['command']
    assert str(tmp_path/'analysis/normalized-rows.json') in commands[1]['command']
    assert str(tmp_path/'analysis/core-input-index') in commands[2]['command']
    assert str(tmp_path/'core.json') in commands[4]['command']
    assert '--live' not in sum((s['command'] for s in commands), [])


def test_prepare_only_never_executes_and_does_not_claim_completion(tmp_path, monkeypatch):
    path = tmp_path/'plan.json'
    path.write_text(json.dumps(plans(tmp_path)))
    output = tmp_path/'prepared'
    monkeypatch.setattr(sys, 'argv', ['analyze', '--plan', str(path), '--output', str(output), '--prepare-only'])
    monkeypatch.setattr(pipeline, 'execute', lambda *a: pytest.fail('must not execute prepared commands'))
    pipeline.main()
    result = json.loads((output/'prepared-stages.json').read_text())
    assert result['cannot_substitute_for_analysis_bundle_verification'] is True
    assert result['status'] == 'prepared_only_not_validated_or_executed'
    assert not (output/'analysis-completed.json').exists()
    with pytest.raises(ValueError, match='overwrite'):
        pipeline.main()


def test_failed_execution_preserves_attempt_without_completion(tmp_path, monkeypatch):
    path = tmp_path/'plan.json'
    path.write_text(json.dumps(plans(tmp_path)))
    output = tmp_path/'failed'
    monkeypatch.setattr(sys, 'argv', ['analyze', '--plan', str(path), '--output', str(output)])
    def fail(*args):
        raise ValueError('fixture raw evidence missing')
    monkeypatch.setattr(pipeline, 'execute', fail)
    with pytest.raises(ValueError, match='missing'):
        pipeline.main()
    assert (output/'analysis-failed.json').is_file()
    assert not (output/'analysis-completed.json').exists()


def test_core_index_excludes_prompt_only_preserves_original_bytes(tmp_path):
    root = tmp_path/'engine'
    root.mkdir()
    rows, originals = [], {}
    for i in range(72):
        rid = f'core{i}'
        directory = root/rid
        directory.mkdir()
        for name in ('result.json', 'checkpoint.json'):
            path = directory/name
            path.write_text(json.dumps({'run': rid, 'file': name}))
            originals[str(path)] = path.read_bytes()
        rows.extend([{'treatment': 'core-adaptive', 'run_id': rid},
                     {'treatment': 'prompt_only', 'run_id': f'prompt{i}'}])
    index = tmp_path/'index'
    proof = pipeline.index_core({'runs': rows}, root, index)
    assert len(proof) == 72 and len(list(index.glob('*/checkpoint.json'))) == 72
    assert not (index/'prompt0').exists()
    assert (index/'core0').resolve() == root/'core0'
    assert all(Path(p).read_bytes() == data for p, data in originals.items())


def replay_setup(tmp_path):
    plan = plans(tmp_path)
    plan.update(native_results_root=str(tmp_path/'native'), preflight_data={'environments': {'python': 'env'}})
    output = tmp_path/'analysis'
    (output/'replay-logs').mkdir(parents=True)
    (output/'canonical-native').mkdir()
    return {'run_id': 'native1'}, {'python': 'python'}, plan, output


def test_missing_native_is_unavailable_not_zero(tmp_path, monkeypatch):
    args = replay_setup(tmp_path)
    monkeypatch.setattr(pipeline.subprocess, 'Popen', lambda *a, **k: pytest.fail('no missing artifact replay'))
    rid, result = pipeline.replay_native(*args)
    assert rid == 'native1' and result['status'] == 'unavailable'
    assert 'coverage' not in result and Path(result['evidence']['path']).is_file()


def test_replay_timeout_kills_entire_process_group_and_drains(tmp_path, monkeypatch):
    row, target, plan, output = replay_setup(tmp_path)
    artifact = Path(plan['native_results_root'])/row['run_id']/'adaptation-result.json'
    artifact.parent.mkdir(parents=True)
    artifact.write_text('{}')
    events = []
    class Process:
        pid = 123456
        def wait(self, timeout=None):
            events.append(('wait', timeout))
            if timeout is not None:
                raise subprocess.TimeoutExpired('fixture', timeout)
            return -9
    def start(*args, **kwargs):
        assert kwargs['start_new_session'] is True
        return Process()
    monkeypatch.setattr(pipeline.subprocess, 'Popen', start)
    monkeypatch.setattr(pipeline.os, 'killpg', lambda pid, signal: events.append(('killpg', pid)))
    _, result = pipeline.replay_native(row, target, plan, output)
    assert events == [('wait', 240), ('killpg', 123456), ('wait', None)]
    assert result['status'] == 'unavailable'
    assert not (output/'canonical-native/native1/result.json').exists()


def test_normalization_manifest_preserves_bound_auxiliary_selection(tmp_path):
    plan = {key: {'path': key, 'sha256': key} for key in (
        'expected', 'launch_receipt', 'seal', 'analysis_freeze', 'runtime',
        'original_auxiliary_selection')}
    snapshot = tmp_path/'snapshot.json'
    snapshot.write_text('{}')
    result = pipeline.normalization_manifest(plan, snapshot)
    assert result['original_auxiliary_selection'] == plan['original_auxiliary_selection']
    assert result['ledger_snapshot'] == pipeline.ref(snapshot)
    assert set(result) == set(plan) | {'ledger_snapshot'}
    del plan['original_auxiliary_selection']
    with pytest.raises(KeyError):
        pipeline.normalization_manifest(plan, snapshot)


def test_auxiliary_all576_treatments_module_scope_and_unknown_are_preserved(tmp_path, monkeypatch):
    from dataclasses import asdict

    from adaptive_testgen.context import build_context
    from adaptive_testgen.schema import Coverage, Target
    source = 'def f(x):\n    if x:\n        return 1\n    return 0\n'
    (tmp_path/'m.py').write_text(source)
    coverage = Coverage({Target('m.py', 2, 3), Target('m.py', 2, 4)}, set()).to_dict()
    states, planned, audited, contexts = {}, [], [], []
    for i in range(576):
        rid = str(i)
        policy = 'prompt_only' if i == 1 else 'reconstruct'
        config = dict(project_root=str(tmp_path), target_file='m.py', strategy='adaptive', source_presentation=policy)
        view = build_context(source, None if i == 1 else 'f', set(), 'full')
        if i == 1:
            view.metadata['source_scope'] = 'module'
        if i == 2:
            view.text = 'compressed opaque snippet'
            view.metadata.pop('line_map', None)
            view.metadata['renderer'] = 'llmlingua2'
        saved = dict(view=asdict(view), active_target={'qualname': 'f'}, source_scope='module' if i == 1 else 'callable',
                     requested_targets=[], coverage_snapshot=coverage)
        states[rid] = dict(run_id=rid, config=config, contexts=[saved], initial_coverage=coverage)
        planned.append(dict(run_id=rid, runner_kind='engine', treatment='prompt_only' if i == 1 else 'core-adaptive',
                            config=config, target_id='m', repeat=0))
        audited.append(dict(run_id=rid, checkpoint=rid, checkpoint_sha256='x'))
        if i < 3:
            contexts.append(dict(run_id=rid, context_index=0, status='sent_exact'))
    monkeypatch.setattr(pipeline, 'reference', lambda value: {'state': states[value['path']]})
    audit = dict(runs=audited, contexts=contexts, requests=[dict(run_id='0', request_id='unknown',
        match_status='ambiguous', active_context_index=None, context_indices_in_history=[])])
    report = pipeline.auxiliary_exposure({'runs': planned}, audit)
    assert len(report['contexts']) == 3 and report['engine_count'] == 576
    prompt = report['contexts'][1]
    assert prompt['treatment'] == 'prompt_only' and prompt['source_scope'] == 'module'
    assert prompt['decomposition']['texts']['R'] == source
    assert prompt['full_module_with_shared_support']['source_and_anchors']['alternatives'] == 2
    assert report['contexts'][2]['decomposition']['source_tokens']['applied_structure_reduction'] is None
    assert report['contexts'][2]['decomposition']['deleted_original_statement_heads'] is None
    assert report['contexts'][2]['decomposition']['source_rendering']['applied_pruning_guard_rewrite_F_minus_G'] is None
    assert report['structural_decomposition_unsupported'][0]['run_id'] == '2'
    assert report['unattributed_requests'][0]['request_id'] == 'unknown'
    audit['runs'].pop()
    with pytest.raises(ValueError, match='engine576'):
        pipeline.auxiliary_exposure({'runs': planned}, audit)


@pytest.mark.parametrize('failure', [None, 'secondary_controls', 'native'])
def test_mocked_full_stage_wiring_only_completes_after_all_proofs(tmp_path, monkeypatch, failure):
    """Wiring test only: raw-proof validators are mocked, never a real formal receipt."""
    from types import SimpleNamespace

    import adaptive_testgen.generation.engine as engine

    plan = plans(tmp_path)
    plan.update(runtime_path=str(Path(pipeline.__file__).parents[1]),
                native_results_root=str(tmp_path/'native'), canonical_ledger=str(tmp_path/'ledger'))
    Path(plan['canonical_ledger']).write_text('{}')
    output = tmp_path/'out'
    (output/'logs').mkdir(parents=True)
    objects = {}
    for key in ('launch_receipt', 'seal', 'analysis_freeze', 'completion_receipt', 'comparison_policy',
                'original_auxiliary_selection', 'batch_status'):
        plan[key] = {'path': key, 'sha256': key}
    core = [dict(run_id=f'{i:024}', config={'rid': f'{i:024}'}, treatment='core-adaptive', runner_kind='engine') for i in range(72)]
    native = [dict(run_id=f'n{i}', target_id='target', treatment='native', runner_kind='native_coverup') for i in range(72)]
    expected = {'runs': core+native, 'native_pairs': [], 'target_metadata': {'target': {'python': 'p'}}}
    objects.update({plan['expected']['path']: expected,
        'launch_receipt': dict(seal=plan['seal'], expected=plan['expected'], runtime=plan['runtime'],
                              manifest={'path': 'manifest'}, ledger=plan['canonical_ledger'], preflight={'path': 'proof'}),
        'seal': dict(files={}, manifest={'path': 'manifest'}, runtime=plan['runtime']),
        'analysis_freeze': {'files': {}}, 'completion_receipt': dict(exit_code=0, launch_receipt=plan['launch_receipt'], seal=plan['seal']),
        'original_auxiliary_selection': {}, 'batch_status': [],
        'manifest': dict(adaptive_output_root=plan['engine_results_root'], native_output_root=plan['native_results_root']),
        'proof': {'environments': {'p': 'env'}},
        plan['core_branch_design']['path']: {},
        plan['core_branch_protocol']['path']: dict(design=plan['core_branch_design'], runs=[r['config'] for r in core])})
    monkeypatch.setattr(pipeline, 'reference', lambda value: objects[value['path']] if value['path'] in objects else json.loads(Path(value['path']).read_text()))
    monkeypatch.setattr(pipeline, 'sha', lambda path: 'comparison_policy' if str(path) == 'comparison_policy' else 'hash')
    scripts = Path(plan['runtime_path'])/'scripts'
    objects['analysis_freeze']['files'] = {str(p.resolve()): 'hash' for p in scripts.glob('*.py')}
    monkeypatch.setattr(pipeline.legacy, 'verify_hashes', lambda value: None)
    monkeypatch.setattr(pipeline.primary, 'verify_analysis_implementation', lambda *a: None)
    monkeypatch.setattr(pipeline.primary, 'validate_preflight', lambda *a: None)
    monkeypatch.setattr(pipeline.primary, 'primary_design', lambda *a: ({}, {}))
    monkeypatch.setattr(pipeline, 'validate_terminal', lambda *a: None)
    monkeypatch.setattr(engine, 'RunConfig', lambda **c: c)
    monkeypatch.setattr(engine, 'config_dict', lambda c: c)
    monkeypatch.setattr(pipeline.primary, 'digest', lambda c: c['rid'])
    monkeypatch.setattr(pipeline, 'index_core', lambda *a: {})
    monkeypatch.setattr(pipeline, 'auxiliary_exposure', lambda *a: {'engine_count': 576})
    commands = pipeline.stage_commands(plan, output)
    by_script = {Path(s['command'][1]).name: s for s in commands}
    events = []
    def run(command, **kwargs):
        name = Path(command[1]).name
        stage = by_script[name]
        events.append(stage['name'])
        if failure == stage['name']:
            return SimpleNamespace(returncode=1)
        target = Path(command[command.index('--output')+1])
        if name == 'audit-sent-contexts.py':
            target = target/'audit.json'
        elif name == 'decompose-elimination-tokens.py':
            target = target/'decomposition.json'
        elif name == 'analyze-formal-paired-coverage.py':
            target = target/'primary-coverage.json'
            assert len(json.loads((output/'canonical-replay-receipt.json').read_text())['results']) == 72
        target.parent.mkdir(parents=True, exist_ok=True)
        data = dict(expected=plan['expected'], runtime=plan['runtime'], rows=[{}]*576, provenance={}) if name == 'normalize-formal-engine-results.py' else {}
        target.write_text(json.dumps(data))
        if name == 'formal-control-statistics.py':
            assert len(json.loads((output/'normalized-rows.json').read_text())) == 576
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(pipeline.subprocess, 'run', run)
    def replay(row, *args):
        events.append('native:'+row['run_id'])
        return row['run_id'], {'status': 'unavailable'} if failure == 'native' and row['run_id'] == 'n0' else {'path': 'measured', 'sha256': 'hash'}
    monkeypatch.setattr(pipeline, 'replay_native', replay)
    if failure == 'secondary_controls':
        with pytest.raises(ValueError, match='stage failed'):
            pipeline.execute(plan, output)
        assert not any(e.startswith('native:') for e in events)
    else:
        pipeline.execute(plan, output)
        assert sum(e.startswith('native:') for e in events) == 72
    assert (output/'analysis-completed.json').exists() == (failure is None)
    if failure == 'native':
        assert (output/'analysis-incomplete.json').exists()
        assert 'primary_coverage' not in events
