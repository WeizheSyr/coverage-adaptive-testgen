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
