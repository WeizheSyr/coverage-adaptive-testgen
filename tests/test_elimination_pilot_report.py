import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('elimination_pilot_report', Path(__file__).parents[1] / 'scripts/analyze-elimination-pilot.py')
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_spending_includes_failed_unknown_and_zero_call_runs_without_double_cache():
    ledger = {'runs': {'a': {}, 'b': {}}, 'requests': {
        'one': {'run_id': 'a', 'status': 'completed', 'actual_usd': 0.01, 'usage': {'input_tokens': 100, 'cached_tokens': 80, 'output_tokens': 20}},
        'two': {'run_id': 'a', 'status': 'unknown', 'reserved_usd': 0.02},
        'three': {'run_id': 'a', 'status': 'rejected', 'actual_usd': 0},
        'outside': {'run_id': 'c', 'status': 'completed', 'actual_usd': 90, 'usage': {'input_tokens': 99}},
    }}
    result = module.spending(ledger, {'a', 'b'})
    assert result['settled_actual_usd'] == 0.01
    assert result['unknown_pending_reserved_usd'] == 0.02
    assert result['known_usage']['input_tokens'] == 100
    assert result['known_usage']['cached_tokens'] == 80
    assert result['request_count'] == 3 and result['registered_run_count'] == 2
    assert result['usage_missing_request_count'] == 2


def row(strategy, value, repeat=0):
    return {'run_id': strategy + str(repeat), 'project': 'project', 'target_file': 'm.py', 'qualname': None,
            'repeat': repeat, 'budget': 'b', 'protocol_id': 'p', 'variant': {'strategy': strategy}, 'valid': value is not None,
            'line': {'rate': value, 'na_reason': 'invalid' if value is None else None},
            'branch': {'rate': None, 'na_reason': 'zero_denominator'}}


def test_module_repeat_means_and_matched_full_differences_keep_na():
    result = module.descriptive([row('full', 0.25), row('adaptive', 0.75), row('adaptive', None, 1)])
    adaptive = next(item for item in result['module_repeat_descriptives'] if item['strategy'] == 'adaptive')
    assert adaptive['line']['mean'] == 0.75 and adaptive['line']['n'] == 1
    assert adaptive['line']['sample_sd'] is None
    pairs = result['paired_full_differences']
    assert pairs[0]['line_difference'] == 0.5 and pairs[0]['branch_difference'] is None
    assert pairs[1]['na_reason'] == 'missing_full_result'


def test_duplicate_paired_strategy_rejected():
    with pytest.raises(ValueError, match='Duplicate strategy'):
        module.descriptive([row('full', 0.25), row('full', 0.75)])


def test_module_macro_shows_absent_postgain_opportunity_as_na():
    rows = [{'strategy': 'adaptive', 'module': 'a.py', 'phase': 'after_gain', 'state_key': 's',
             'active_request_count': 2, 'source_tokens': 50, 'source_token_retention_ratio': 0.5,
             'common_prompt_tokens': 150, 'full_common_prompt_tokens': 200}]
    summary = module.module_reduction_summary(rows, ['a.py', 'b.py'])
    macro = next(row for row in summary['module_macro_ratios'] if row['strategy'] == 'adaptive' and row['phase'] == 'after_gain' and row['weighting'] == 'active_request')
    assert macro['eligible_modules'] == 1 and macro['total_modules'] == 2
    assert macro['macro_source_ratio_of_sums'] == 0.5
    absent = next(row for row in summary['module_ratios'] if row['module'] == 'b.py' and row['strategy'] == 'adaptive' and row['phase'] == 'after_gain')
    assert absent['source_ratio_of_sums'] is None
    assert absent['na_reason'] == 'no_observed_postgain_opportunity'


def test_shorter_source_without_deleted_statements_is_not_code_elimination():
    base = {'strategy': 'adaptive', 'module': 'm.py', 'phase': 'after_gain',
            'active_request_count': 1, 'source_tokens': 80, 'source_token_retention_ratio': .8,
            'common_prompt_tokens': 180, 'full_common_prompt_tokens': 200}
    rows = [{**base, 'state_key': 'format', 'statement_counts': {'deleted_original_statement_heads': 0}},
            {**base, 'state_key': 'delete', 'statement_counts': {'deleted_original_statement_heads': 3}},
            {**base, 'state_key': 'unclassified'}]
    summary = module.module_reduction_summary(rows, ['m.py'])
    result = next(r for r in summary['module_ratios'] if r['strategy'] == 'adaptive'
                  and r['phase'] == 'after_gain' and r['weighting'] == 'context_occurrence')
    assert result['eligible_context_count'] == 3
    assert result['statement_classified_context_count'] == 2
    assert result['genuine_statement_deletion_context_count'] == 1
    assert result['shorter_without_statement_deletion_context_count'] == 1


def test_complete_payload_counterfactual_preserves_history_and_tools(tmp_path, monkeypatch):
    import json
    from hashlib import sha256

    import tiktoken

    from adaptive_testgen.schema import ContextView

    source = 'def f():\n    return 1\n'
    (tmp_path / 'm.py').write_text(source)
    state = {'config': {'project_root': str(tmp_path), 'target_file': 'm.py', 'qualname': 'f'},
             'initial_coverage': {'universe': [{'path': 'm.py', 'line': 2, 'end': None}], 'covered': []},
             'candidates': [], 'contexts': [{'view': {'text': source, 'source_hash': sha256(source.encode()).hexdigest(), 'metadata': {'support_context': 'import math'}},
                 'active_target': {'qualname': 'f'}, 'dependencies': {'mode': 'prefetch', 'records': [], 'missing': []}}]}
    checkpoint = tmp_path / 'checkpoint.json'
    checkpoint.write_text(json.dumps({'state': state}))
    content = module.reconstruct(state)[0]['content']
    payload = {'model': 'test', 'input': [{'role': 'system', 'content': 'system'}, {'role': 'assistant', 'content': 'retained history ' * 50}, {'role': 'user', 'content': content}], 'tools': [{'name': 'function', 'description': 'tool schema ' * 30}]}
    request_path = tmp_path / 'request.json'
    request_path.write_text(json.dumps({'request': payload}))
    before = request_path.read_bytes()
    monkeypatch.setattr(module, 'build_context', lambda source, qualname, missing, strategy, path: ContextView(text=source if strategy == 'full' else 'return 1', strategy=strategy, retained_lines=[2], source_hash='h'))
    sent = {'runs': [{'run_id': 'r', 'checkpoint': str(checkpoint)}], 'requests': [{'run_id': 'r', 'request_id': 'q', 'match_status': 'exact_unique', 'active_context_index': 0, 'request_path': str(request_path)}]}
    rows = module.complete_request_counterfactual(sent)
    expected = len(tiktoken.get_encoding('o200k_base').encode(json.dumps(payload, sort_keys=True)))
    assert len(rows) == 4
    assert all(row['full_source_serialized_payload_tokens'] == expected for row in rows)
    assert rows[0]['local_token_delta_vs_full'] == 0
    assert request_path.read_bytes() == before


def test_rotation_and_gain_counts_combine_in_postgain_without_dropping_phases():
    base = {'strategy': 'adaptive', 'module': 'm.py', 'active_request_count': 1,
            'common_prompt_tokens': 180, 'full_common_prompt_tokens': 200}
    rows = [{**base, 'phase': 'after_gain', 'state_key': 'a',
             'source_tokens': 50, 'source_token_retention_ratio': .5},
            {**base, 'phase': 'after_rotation', 'state_key': 'b',
             'source_tokens': 80, 'source_token_retention_ratio': .8}]
    result = module.module_reduction_summary(rows, ['m.py'])
    observed = {r['phase']: r for r in result['module_ratios']
                if r['strategy'] == 'adaptive' and r['weighting'] == 'context_occurrence'}
    assert observed['postgain']['source_ratio_of_sums'] == .65
    assert observed['postgain']['eligible_context_count'] == 2
    assert observed['after_gain']['eligible_context_count'] == 1
    assert observed['after_rotation']['eligible_context_count'] == 1
