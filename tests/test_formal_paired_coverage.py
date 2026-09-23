"""Formal primary selection and exact fixed-project arithmetic from synthetic evidence."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('formal_coverage', Path(__file__).parents[1]/'scripts/analyze-formal-paired-coverage.py')
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


def fixture():
    targets, rows, pairs, controls = {}, [], [], []
    for i in range(24):
        tid = f't{i}'
        targets[tid] = {'project': f'p{i//2}', 'project_root': f'/sut/p{i//2}', 'target_file': f'm{i}.py'}
        for r in range(3):
            for treatment, prefix, kind in [('core-adaptive','a','engine'), ('prompt_only','p','engine'),
                                             ('native_coverup','n','native_coverup')]:
                rows.append({'run_id': f'{prefix}{i}-{r}', 'target_id': tid, 'repeat': r,
                             'treatment': treatment, 'runner_kind': kind})
            pairs.append({'target_id': tid, 'repeat': r, 'adaptive_run_id': f'a{i}-{r}', 'native_run_id': f'n{i}-{r}'})
            if i in range(0, 16, 2):
                rid = f's{i}-{r}'
                rows.append({'run_id': rid, 'target_id': tid, 'repeat': r,
                             'treatment': 'adaptive-native-support', 'runner_kind': 'engine'})
                controls.append({'analysis': 'support', 'control_run_id': f'a{i}-{r}', 'treatment_run_id': rid})
    while len(rows) < 648:
        rows.append({'run_id': f'other{len(rows)}', 'treatment': 'other', 'runner_kind': 'engine'})
    expected = {'identity_complete': True, 'expected_run_count': 648, 'engine_run_count': 576,
                'native_run_count': 72, 'runs': rows, 'target_metadata': targets,
                'native_pairs': pairs, 'controls': controls}
    proof = {'module_universe_hashes': {tid: 'a'*64 for tid in targets}}
    return expected, proof


def test_only_core_adaptive72_never_prompt_only_strategy_population():
    expected, proof = fixture()
    design, _ = analysis.primary_design(expected, proof)
    assert len(design['pairs']) == 72 and len(design['modules']) == 24
    assert all(p['adaptive_run_id'].startswith('a') for p in design['pairs'])
    expected['native_pairs'][0]['adaptive_run_id'] = 'p0-0'
    with pytest.raises(ValueError, match='non-core'):
        analysis.primary_design(expected, proof)


@pytest.mark.parametrize('change', ['missing', 'duplicate', 'repeat', 'native_swap'])
def test_primary_population_failclosed(change):
    expected, proof = fixture()
    if change == 'missing':
        expected['native_pairs'].pop()
    elif change == 'duplicate':
        expected['native_pairs'][1] = expected['native_pairs'][0]
    elif change == 'repeat':
        expected['native_pairs'][0]['repeat'] = 3
    else:
        expected['native_pairs'][0]['native_run_id'] = 'n1-0'
    with pytest.raises(ValueError):
        analysis.primary_design(expected, proof)


def synthetic_bounds(expected):
    pairs = []
    for p in expected['native_pairs']:
        i = int(p['target_id'][1:])
        target = expected['target_metadata'][p['target_id']]
        branch_den = 2 if i in (0, 2, 3) else 0
        value = 0 if i == 0 else 1
        pairs.append({'module_id': target['project_root']+'::'+target['target_file'], 'repeat': p['repeat'],
                      'line': {'denominator': 10, 'status': 'bounded',
                               'difference': [{'fraction': [1, 10]}, {'fraction': [1, 5]}]},
                      'branch': {'denominator': branch_den, 'status': 'bounded' if branch_den else 'structural_na',
                                 'difference': [{'fraction': [value, 1]}]*2 if branch_den else None}})
    return {'evidence_status': 'complete', 'adaptive_all_valid': True, 'pairs': pairs}


def test_project_weight_is_primary_when_branch_na_changes_module_weights():
    expected, _ = fixture()
    data = analysis.statistics_input(expected, synthetic_bounds(expected))
    result = analysis.helper('formal-paired-statistics').summarize(data, draws=100)
    main = result['populations']['main']
    assert main['project_equal_primary']['branch']['lower'] == {'numerator': 1, 'denominator': 2}
    assert main['module_equal_sensitivity']['branch']['lower'] == {'numerator': 2, 'denominator': 3}
    assert main['cell_count'] == 72
    assert result['populations']['auxiliary']['cell_count'] == 24
    assert main['project_equal_primary']['line']['lower'] == {'numerator': 1, 'denominator': 10}
    assert main['bootstrap']['metrics']['branch']['undefined_draws'] > 0


def test_invalid_adaptive_not_promoted_to_arithmetic_bounds():
    expected, _ = fixture()
    core = synthetic_bounds(expected)
    core['adaptive_all_valid'] = False
    with pytest.raises(ValueError, match='Unresolved'):
        analysis.statistics_input(expected, core)


def usage(tmp_path):
    payload = {'model': 'gpt-6-luna', 'reasoning': {'effort': 'none'}, 'temperature': 0,
               'max_output_tokens': 2048, 'input': [{'role': 'user', 'content': 'hello'}]}
    ib = len(json.dumps(payload, ensure_ascii=False).encode())+512
    prices = {'input_per_million': .1, 'output_per_million': .5,
              'cached_per_million': .01, 'cache_write_per_million': .125}
    ledger = {'prices': prices, 'runs': {'n': {'limits': dict(analysis.CAPS)}},
              'requests': {'q': {'run_id': 'n', 'status': 'unknown', 'reserved_tokens': ib+2048,
                                  'reserved_usd': (ib*.125+2048*.5)/1e6}}}
    audit = {'request_id': 'q', 'run_id': 'n', 'request': payload, 'status': 'unknown'}
    (tmp_path/'q.json').write_text(json.dumps(audit))
    return ledger, audit, ib


def test_formal_unknown_accounting_keeps_exact_bounds_and_caps(tmp_path):
    ledger, _, ib = usage(tmp_path)
    rows, hashes = analysis.formal_usage({'n': 'native'}, ledger, tmp_path)
    assert rows[0]['unknown_input_bound'] == ib and rows[0]['unknown_output_bound'] == 2048
    assert rows[0]['known_usd'] == 0 and rows[0]['cost_interval_usd'][1] > 0
    assert len(hashes) == 1
    ledger['runs']['n']['limits']['calls'] = 28
    with pytest.raises(ValueError, match='caps'):
        analysis.formal_usage({'n': 'native'}, ledger, tmp_path)


@pytest.mark.parametrize('change', ['missing', 'extra', 'pending', 'reservation', 'native_repair', 'raw_usage'])
def test_request_inventory_and_usage_failclosed(tmp_path, change):
    ledger, audit, _ = usage(tmp_path)
    if change == 'missing':
        (tmp_path/'q.json').unlink()
    elif change == 'extra':
        (tmp_path/'extra.json').write_text(json.dumps(dict(audit, request_id='extra')))
    elif change == 'pending':
        ledger['requests']['q']['status'] = 'pending'
    elif change == 'reservation':
        ledger['requests']['q']['reserved_tokens'] += 1
    elif change == 'native_repair':
        audit['request'].update(temperature=.7, top_p=.95)
        (tmp_path/'q.json').write_text(json.dumps(audit))
    else:
        audit['usage'] = {'input_tokens': 1, 'output_tokens': 1}
        (tmp_path/'q.json').write_text(json.dumps(audit))
    with pytest.raises(ValueError):
        analysis.formal_usage({'n': 'native'}, ledger, tmp_path)


def test_existing_endpoint_validator_rejects_coverage_not_measured_twice():
    coverage = {'universe': [], 'covered': []}
    endpoint = {'valid': True, 'accepted_count': 1, 'coverage': coverage,
                'final_execution': {'coverage': coverage, 'outcome': 'passed',
                                    'details': {'measurement_schema': 'canonical-source-v2', 'replay': []}}}
    with pytest.raises(ValueError, match='two successful'):
        analysis.legacy.validate_endpoint(endpoint)
    changed = copy.deepcopy(endpoint)
    changed['final_execution']['coverage'] = {'universe': [1], 'covered': []}
    with pytest.raises(ValueError, match='Reported coverage'):
        analysis.legacy.validate_endpoint(changed)


def test_known_actual_usage_cost_raw_response_link(tmp_path):
    ledger, audit, _ = usage(tmp_path)
    observed = {'input_tokens': 100, 'output_tokens': 20, 'cached_tokens': 30, 'cache_write_tokens': 0, 'reasoning_tokens': 0}
    audit.update(status='received', usage=observed, response={'usage': {
        'input_tokens': 100, 'output_tokens': 20, 'input_tokens_details': {'cached_tokens': 30}}})
    (tmp_path/'q.json').write_text(json.dumps(audit))
    cost = (70*.1+30*.01+20*.5)/1e6
    ledger['requests']['q'].update(status='completed', usage=observed, actual_usd=cost)
    rows, _ = analysis.formal_usage({'n': 'native'}, ledger, tmp_path)
    assert rows[0]['input_tokens'] == 100 and rows[0]['cached_tokens'] == 30
    assert rows[0]['cost_interval_usd'] == [cost, cost]
    ledger['requests']['q']['actual_usd'] = 0
    with pytest.raises(ValueError, match='cost differs'):
        analysis.formal_usage({'n': 'native'}, ledger, tmp_path)


def test_typed_skip_and_invalid_adaptive_reach_formal_statistics_unchanged():
    # Reuse canonical structured execution fixtures, not fabricated classification labels.
    spec = importlib.util.spec_from_file_location('canonical_bounds_fixture', Path(__file__).with_name('test_paired_bounds.py'))
    fixtures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)
    design, cells, adaptive, native, gate = fixtures.fixture(modules=24, repeats=3)
    design['scope'] = 'formal'
    expected, _ = fixture()
    for i, target in enumerate(expected['target_metadata'].values()):
        target['project_root'], target['target_file'] = '/sut', f'm{i}.py'
    fixtures.skip(native['n0-0'])
    core, statistics = analysis.analyze_validated(expected, design, cells, adaptive, native, gate)
    assert core['classifications'][0]['native_classification'] == 'algorithmic_invalid_skip'
    assert core['pairs'][0]['line']['difference'][0]['fraction'] == [0, 1]
    assert core['pairs'][0]['line']['difference'][1]['fraction'] == [1, 1]
    assert statistics['populations']['main']['cell_count'] == 72
    adaptive['a0-0']['valid'] = False
    _, unresolved = analysis.analyze_validated(expected, design, cells, adaptive, native, gate)
    assert unresolved is None


@pytest.mark.parametrize('passed', [False, None, 1, 'true'])
def test_preflight_selfdeclared_nonboolean_or_failure_rejected(passed):
    proof = {'passed': passed, 'expected_sha256': 'matrix', 'runtime': {'commit': 'a'}}
    with pytest.raises(ValueError, match='Preflight not passed'):
        analysis.validate_preflight(proof, {'sha256': 'matrix'}, {'commit': 'a'})


def test_preflight_pass_still_requires_matrix_and_runtime():
    proof = {'passed': True, 'expected_sha256': 'matrix', 'runtime': {'commit': 'a'}}
    analysis.validate_preflight(proof, {'sha256': 'matrix'}, {'commit': 'a'})
    with pytest.raises(ValueError):
        analysis.validate_preflight(proof, {'sha256': 'other'}, {'commit': 'a'})
    with pytest.raises(ValueError):
        analysis.validate_preflight(proof, {'sha256': 'matrix'}, {'commit': 'b'})


def implementation_fixture(monkeypatch):
    from adaptive_testgen.generation import engine
    runtime = engine.code_provenance()
    runtime['dirty'] = False
    monkeypatch.setattr(engine, 'code_provenance', lambda: copy.deepcopy(runtime))
    root = Path(engine.__file__).resolve().parents[3]
    files = {str((root/name).resolve()): h for name, h in runtime['source_files'].items()}
    files.update({str(root/'scripts'/name): analysis.file_hash(root/'scripts'/name)
                  for name in analysis.ANALYSIS_SCRIPTS})
    return runtime, {'files': files}, root


def test_actual_loaded_implementation_and_all_helpers_hash_bound(monkeypatch):
    runtime, freeze, root = implementation_fixture(monkeypatch)
    analysis.verify_analysis_implementation(runtime, freeze)
    for name in analysis.ANALYSIS_SCRIPTS:
        changed = copy.deepcopy(freeze)
        changed['files'].pop(str(root/'scripts'/name))
        with pytest.raises(ValueError, match='absent or changed'):
            analysis.verify_analysis_implementation(runtime, changed)
    changed = copy.deepcopy(freeze)
    source = next(iter(runtime['source_files']))
    changed['files'][str(root/source)] = 'tampered'
    with pytest.raises(ValueError, match='absent or changed'):
        analysis.verify_analysis_implementation(runtime, changed)


def test_wrong_pythonpath_runtime_and_loaded_helper_rejected(monkeypatch, tmp_path):
    runtime, freeze, _ = implementation_fixture(monkeypatch)
    claimed = copy.deepcopy(runtime)
    claimed['commit'] = '0'*40
    with pytest.raises(ValueError, match='Loaded analysis package'):
        analysis.verify_analysis_implementation(claimed, freeze)
    monkeypatch.setattr(analysis.legacy, '__file__', str(tmp_path/'compare-native-coverup.py'))
    with pytest.raises(ValueError, match='Loaded analysis helpers'):
        analysis.verify_analysis_implementation(runtime, freeze)
