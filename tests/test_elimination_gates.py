import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('elimination_gates', Path(__file__).parents[1] / 'scripts/evaluate-elimination-gates.py')
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture_data(tmp_path, adaptive=10000, full=1000, unknown_arm='full'):
    plans, results = [], []
    ledger = {'runs': {}, 'requests': {}}
    for strategy, known in [('full', full), ('adaptive', adaptive), ('legacy_backward', 2000)]:
        config = {'project_root': 'p', 'target_file': 'm.py', 'qualname': None,
                  'strategy': strategy, 'repeat': 0}
        rid = module.digest(config)[:24]
        plans.append(config)
        targets = [{'path': 'm.py', 'line': 1, 'end': None}, {'path': 'm.py', 'line': 1, 'end': 2}]
        results.append({'config': config, 'run_id': rid, 'valid': True,
                        'coverage': {'universe': targets, 'covered': targets}})
        ledger['runs'][rid] = {}
        ledger['requests'][strategy] = {'run_id': rid, 'usage': {'input_tokens': known}}
        if strategy == unknown_arm:
            payload = {'input': [], 'max_output_tokens': 10}
            bound = len(json.dumps(payload, ensure_ascii=False).encode()) + 512
            ledger['requests']['unknown'] = {'run_id': rid, 'reserved_tokens': bound + 10}
            (tmp_path / 'unknown.json').write_text(json.dumps({'request_id': 'unknown', 'run_id': rid, 'request': payload}))
    return plans, results, {}, ledger


def test_unknown_favorable_bound_still_fails_and_legacy_is_separate(tmp_path):
    data = fixture_data(tmp_path)
    result = module.evaluate(*data, tmp_path)
    assert result['summary']['input_gate_decision'] == 'robust_fail'
    assert result['summary']['ratio_lower_bound'] > 1
    assert result['adaptive_vs_legacy_secondary']['known_only_ratio'] == 5
    assert result['summary']['coverage_gate_decision'] == 'pass'
    assert result['source_gate_status'] == 'unresolved_missing_analysis'


def test_unknown_straddles_not_missing_zero_pass(tmp_path):
    result = module.evaluate(*fixture_data(tmp_path, adaptive=1000, full=1200, unknown_arm='adaptive'), tmp_path)
    assert result['summary']['known_only_ratio'] < 1
    assert result['summary']['input_gate_decision'] == 'unresolved_missing_usage'
    assert result['summary']['ratio_upper_bound'] > 1


def test_missing_planned_cell_rejected(tmp_path):
    plans, results, _, _ = fixture_data(tmp_path)
    with pytest.raises(ValueError, match='Missing'):
        module.validate_matrix(plans, results[:-1])


def test_mismatched_reservation_rejected(tmp_path):
    plans, results, analysis, ledger = fixture_data(tmp_path)
    ledger['requests']['unknown']['reserved_tokens'] += 1
    with pytest.raises(ValueError, match='reservation'):
        module.evaluate(plans, results, analysis, ledger, tmp_path)


def test_incomplete_coverage_never_success_only_average(tmp_path):
    data = fixture_data(tmp_path)
    data[1][1]['valid'] = False
    result = module.evaluate(*data, tmp_path)
    assert result['summary']['coverage_gate_decision'] == 'unresolved_missing_coverage'


def test_unequal_repeat_sets_rejected(tmp_path):
    plans, results, _, _ = fixture_data(tmp_path)
    plans[1] = {**plans[1], 'repeat': 1}
    results[1]['config'] = plans[1]
    results[1]['run_id'] = module.digest(plans[1])[:24]
    with pytest.raises(ValueError, match='repeat sets'):
        module.validate_matrix(plans, results)


def test_output_refuses_overwrite_before_reading_inputs(tmp_path, monkeypatch):
    output = tmp_path / 'existing.json'
    output.write_text('preserve')
    args = ['evaluate-elimination-gates.py']
    for name in ['protocol', 'results', 'analysis', 'ledger', 'audit-dir']:
        args.extend(['--' + name, str(tmp_path / 'absent')])
    args.extend(['--output', str(output)])
    monkeypatch.setattr('sys.argv', args)
    with pytest.raises(FileExistsError):
        module.main()
    assert output.read_text() == 'preserve'


def test_source_gate_uses_only_adaptive_actual_states(tmp_path):
    plans, results, _, ledger = fixture_data(tmp_path)
    row = {'strategy': 'adaptive', 'phase': 'after_gain', 'weighting': 'active_request',
           'eligible_modules': 1, 'total_modules': 1, 'macro_source_ratio_of_sums': .95}
    analysis = {'reduction_state_populations': {'adaptive': {'module_macro_ratios': [row]}},
                'reduction_weightings': {'module_macro_ratios': [{**row, 'macro_source_ratio_of_sums': .5}]}}
    out = module.evaluate(plans, results, analysis, ledger, tmp_path)
    assert out['adaptive_own_postgain_source_gates'][0]['gate_decision'] == 'fail'


def remove_branch_targets(data):
    for result in data[1]:
        for key in ['universe', 'covered']:
            result['coverage'][key] = [t for t in result['coverage'][key] if t['end'] is None]


def add_positive_module(data):
    """Add a paired module with both metrics; preserve first module's input cells."""
    plans, results, _, ledger = data
    for strategy in ['full', 'adaptive', 'legacy_backward']:
        config = {**plans[0], 'target_file': 'positive.py', 'strategy': strategy}
        rid = module.digest(config)[:24]
        targets = [{'path': 'positive.py', 'line': 1, 'end': None},
                   {'path': 'positive.py', 'line': 1, 'end': 2}]
        plans.append(config)
        results.append({'config': config, 'run_id': rid, 'valid': True,
                        'coverage': {'universe': targets, 'covered': targets}})
        ledger['runs'][rid] = {}
        ledger['requests'][rid] = {'run_id': rid, 'usage': {'input_tokens': 1000}}


def test_all_zero_branch_is_explicit_structural_na_not_missing(tmp_path):
    data = fixture_data(tmp_path, unknown_arm=None)
    remove_branch_targets(data)
    out = module.evaluate(*data, tmp_path)
    assert out['summary']['coverage_gate_decision'] == 'pass_applicable_metrics'
    assert out['summary']['branch_difference_pp'] is None
    assert out['summary']['coverage_metrics']['branch']['status'] == 'structural_na'
    assert out['summary']['coverage_metrics']['branch']['structural_na_module_count'] == 1
    for row in out['runs']:
        assert row['coverage_denominators'] == {'line': 1, 'branch': 0}
        assert row['coverage_status']['branch'] == 'structural_na'
        assert row['coverage']['branch'] is None
    assert out['modules'][0]['arms']['full']['coverage_denominators']['branch'] == 0
    assert out['summary']['known_only_ratio'] == 10


def test_mixed_zero_branch_retains_input_and_line_and_compares_positive_pair(tmp_path):
    data = fixture_data(tmp_path, unknown_arm=None)
    remove_branch_targets(data)
    # Line outcome on zero-branch module still contributes, despite branch NA.
    data[1][1]['coverage']['covered'] = []
    add_positive_module(data)
    out = module.evaluate(*data, tmp_path)
    assert out['summary']['known_only_ratio'] == 5.5
    assert out['summary']['line_difference_pp'] == -50
    assert out['summary']['branch_difference_pp'] == 0
    metric = out['summary']['coverage_metrics']['branch']
    assert metric['applicable_module_count'] == metric['structural_na_module_count'] == 1
    assert metric['status'] == 'pass'
    assert out['summary']['coverage_gate_decision'] == 'fail'


def test_invalid_positive_run_not_removed_beside_structural_na(tmp_path):
    data = fixture_data(tmp_path, unknown_arm=None)
    remove_branch_targets(data)
    add_positive_module(data)
    data[1][-2]['valid'] = False
    out = module.evaluate(*data, tmp_path)
    assert out['summary']['coverage_gate_decision'] == 'unresolved_missing_coverage'
    metric = out['summary']['coverage_metrics']['branch']
    assert metric['unresolved_module_count'] == 1
    assert metric['difference_pp'] is None
    assert out['runs'][-2]['coverage_status']['branch'] == 'unresolved_missing_coverage'
    assert out['runs'][-2]['coverage_denominators']['branch'] == 1


def test_invalid_line_on_zero_branch_module_remains_unresolved(tmp_path):
    data = fixture_data(tmp_path, unknown_arm=None)
    remove_branch_targets(data)
    data[1][1]['valid'] = False
    out = module.evaluate(*data, tmp_path)
    assert out['summary']['coverage_metrics']['branch']['status'] == 'structural_na'
    assert out['summary']['coverage_metrics']['line']['status'] == 'unresolved_missing_coverage'
    assert out['summary']['coverage_gate_decision'] == 'unresolved_missing_coverage'


def test_all_empty_universes_have_no_applicable_metric(tmp_path):
    data = fixture_data(tmp_path, unknown_arm=None)
    for result in data[1]:
        result['coverage'] = {'universe': [], 'covered': []}
    out = module.evaluate(*data, tmp_path)
    assert out['summary']['coverage_gate_decision'] == 'unresolved_no_applicable_metrics'
    assert all(m['status'] == 'structural_na' for m in out['summary']['coverage_metrics'].values())
    assert out['summary']['known_only_ratio'] == 10


@pytest.mark.parametrize('same_size', [False, True])
def test_structural_na_requires_identical_target_universe(tmp_path, same_size):
    data = fixture_data(tmp_path, unknown_arm=None)
    remove_branch_targets(data)
    target = {'path': 'm.py', 'line': 9, 'end': None if same_size else 10}
    data[1][1]['coverage'] = {'universe': [target], 'covered': [target]}
    with pytest.raises(ValueError, match='universe differs'):
        module.evaluate(*data, tmp_path)
