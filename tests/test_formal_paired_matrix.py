"""Guarded formal scope/control construction, no execution or provider calls."""
import copy
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location('formal_matrix', ROOT/'scripts/build-formal-paired-matrix.py')
matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(matrix)


@pytest.fixture
def inputs(tmp_path):
    old = json.loads((ROOT/'configs/formal-candidate-v6/expected.json').read_text())
    auxiliary = json.loads((ROOT/'configs/formal-candidate-v6/auxiliary-selection.json').read_text())
    receipt = tmp_path/'receipt.json'
    receipt.write_text(json.dumps({'commit': matrix.UPSTREAM_COMMIT}))
    mapping = {}
    for tid, target in old['target_metadata'].items():
        root = tmp_path/target['project']
        source = root/target['target_file']
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text('def f(x):\n    return x\n')
        target.update(project_root=str(root), python=sys.executable, source_sha256=matrix.sha(source))
        mapping[tid] = {'python': sys.executable, 'source_dir': str(root), 'source_receipt': str(receipt)}
    for row in old['runs']:
        target = old['target_metadata'][row['target_id']]
        row['config']['project_root'] = target['project_root']
        row['config']['python'] = sys.executable
    return old, auxiliary, mapping


def test_full_648_identity_controls_and_fixed_populations(inputs):
    old, auxiliary, mapping = inputs
    result = matrix.build(old, auxiliary, label='new-formal-test', native_mapping=mapping)
    assert result['identity_complete'] and result['expected_run_count'] == 648
    assert result['engine_run_count'] == 576 and result['native_run_count'] == 72
    assert result['sum_call_ceilings'] == 7776
    assert result['sum_token_ceilings'] == 81000000 and result['sum_usd_ceilings'] == 97.2
    counts = Counter(r['treatment'] for r in result['runs'])
    assert all(counts['core-'+s] == 72 for s in ('full', 'cfg', 'legacy_backward', 'adaptive'))
    assert counts['prompt_only'] == counts['native_coverup'] == 72
    assert all(counts['history-'+s+'-'+h] == 24 for s in ('full', 'adaptive') for h in ('reset', 'retain'))
    assert len(result['native_pairs']) == 72
    assert len({r['run_id'] for r in result['runs']}) == 648
    assert set(result['target_metadata']) == set(old['target_metadata'])
    assert result['dry_run_only'] and result['preflight'] == 'PENDING'
    matrix.validate_controls([r for r in result['runs'] if r['runner_kind'] == 'engine'], result['controls'])
    by_id = {r['run_id']: r for r in result['runs']}
    for edge in result['controls']:
        if edge['analysis'] == 'history':
            assert by_id[edge['control_run_id']]['treatment'].endswith('-reset')
            assert 'criterion_policy' not in by_id[edge['control_run_id']]['config']
    assert result == matrix.build(old, auxiliary, label='new-formal-test', native_mapping=mapping)


def test_engine_only_does_not_fabricate_native_identity(inputs):
    old, auxiliary, _ = inputs
    result = matrix.build(old, auxiliary, label='new-formal-test', engine_only=True)
    assert result['expected_run_count'] == 576 and result['planned_total'] == 648
    assert not result['identity_complete'] and result['native_run_count'] == 0
    assert len(result['native_requirements']) == 24
    assert all('run_id' not in x for x in result['native_requirements'])


@pytest.mark.parametrize('mutation', ['missing', 'extra', 'relative', 'bad_type', 'bad_python', 'receipt'])
def test_missing_or_invalid_native_mapping_fails(inputs, mutation):
    old, auxiliary, mapping = inputs
    tid = next(iter(mapping))
    if mutation == 'missing':
        mapping.pop(tid)
    elif mutation == 'extra':
        mapping['unknown'] = mapping[tid]
    elif mutation == 'relative':
        mapping[tid]['source_dir'] = '.'
    elif mutation == 'bad_type':
        mapping[tid]['python'] = 3
    elif mutation == 'bad_python':
        mapping[tid]['python'] = '/does/not/exist'
    else:
        Path(mapping[tid]['source_receipt']).write_text('{"commit":"wrong"}')
    with pytest.raises(ValueError):
        matrix.build(old, auxiliary, label='new-formal-test', native_mapping=mapping)


def test_control_validator_detects_confounded_history_and_prompt(inputs):
    old, auxiliary, _ = inputs
    result = matrix.build(old, auxiliary, label='new-formal-test', engine_only=True)
    for analysis in ('history', 'prompt_only', 'support', 'dependency', 'static_slice', 'llmlingua2'):
        rows = copy.deepcopy(result['runs'])
        edge = next(e for e in result['controls'] if e['analysis'] == analysis)
        row = next(r for r in rows if r['run_id'] == edge['treatment_run_id'])
        row['config']['max_calls'] = 13
        with pytest.raises(ValueError, match='Non-isolated'):
            matrix.validate_controls(rows, result['controls'])


def test_changed_source_and_missing_fixed_target_fail(inputs):
    old, auxiliary, _ = inputs
    target = next(iter(old['target_metadata'].values()))
    (Path(target['project_root'])/target['target_file']).write_text('changed')
    with pytest.raises(ValueError, match='source changed'):
        matrix.build(old, auxiliary, label='new-formal-test', engine_only=True)
    old['target_metadata'].pop(next(iter(old['target_metadata'])))
    with pytest.raises(ValueError, match='24 modules'):
        matrix.build(old, auxiliary, label='new-formal-test', engine_only=True)


def test_real_fixed_engine_matrix_read_only():
    old = json.loads((ROOT/'configs/formal-candidate-v6/expected.json').read_text())
    auxiliary = json.loads((ROOT/'configs/formal-candidate-v6/auxiliary-selection.json').read_text())
    result = matrix.build(old, auxiliary, label='formal-paired-offline-test', engine_only=True)
    assert result['expected_run_count'] == 576 and len(result['target_metadata']) == 24


def test_cli_fresh_guarded_output_and_refuse_overwrite(inputs, tmp_path, monkeypatch):
    old, auxiliary, _ = inputs
    old_path, aux_path = tmp_path/'old.json', tmp_path/'aux.json'
    old_path.write_text(json.dumps(old))
    aux_path.write_text(json.dumps(auxiliary))
    output = tmp_path/'proposal'
    monkeypatch.setattr(sys, 'argv', ['build', '--original', str(old_path), '--auxiliary', str(aux_path),
        '--budget-label', 'formal-cli-test', '--engine-only', '--output', str(output)])
    matrix.main()
    expected = json.loads((output/'expected.json').read_text())
    assert expected['provenance'][str(old_path)] == matrix.sha(old_path)
    assert len(json.loads((output/'engine.json').read_text())['runs']) == 576
    native = json.loads((output/'native-coverup.json').read_text())
    assert native['configs'] == [] and not native['identity_complete'] and native['dry_run_only']
    with pytest.raises(ValueError, match='overwrite'):
        matrix.main()


@pytest.mark.parametrize('mutation', ['wrong_sibling', 'nonruntime_commit_key'])
def test_native_runtime_receipt_and_scan_scope_must_match(inputs, mutation):
    old, auxiliary, mapping = inputs
    tid = next(iter(mapping))
    if mutation == 'wrong_sibling':
        sibling = Path(mapping[tid]['source_dir'])/'unrelated-package'
        sibling.mkdir()
        mapping[tid]['source_dir'] = str(sibling)
        message = 'does not contain target'
    else:
        Path(mapping[tid]['source_receipt']).write_text(json.dumps({'upstream_commit': matrix.UPSTREAM_COMMIT}))
        message = 'official upstream'
    with pytest.raises(ValueError, match=message):
        matrix.build(old, auxiliary, label='new-formal-test', native_mapping=mapping)
