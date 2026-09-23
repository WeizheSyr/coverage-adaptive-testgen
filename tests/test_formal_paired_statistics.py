"""Hand-computed fixed-population arithmetic; no experiment outcomes or API."""
import copy
import importlib.util
from fractions import Fraction
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('paired_stats', Path(__file__).parents[1]/'scripts/formal-paired-statistics.py')
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)


def ratio(n, d=1):
    return {'numerator': n, 'denominator': d}


def bounded(n, d=1, upper=None):
    return {'lower': ratio(n, d), 'upper': ratio(n if upper is None else upper, d)}


def population():
    # Equal modules: (0 + 1 + 1)/3 = 2/3; equal projects: ((0+1)/2 + 1)/2 = 3/4.
    return {'evidence_status': 'complete', 'all_adaptive_valid': True, 'repeat_ids': [0, 1],
            'projects': [{'project_id': 'A', 'modules': [
                {'module_id': 'a', 'universes': {'line': 10, 'branch': 2}},
                {'module_id': 'b', 'universes': {'line': 20, 'branch': 0}}]},
                {'project_id': 'B', 'modules': [{'module_id': 'c', 'universes': {'line': 2, 'branch': 0}}]}],
            'cells': [{'project_id': p, 'module_id': m, 'repeat': r,
                       'metrics': {'line': bounded(n), 'branch': bounded(1, 2) if m == 'a' else None}}
                      for p, m, n in [('A', 'a', 0), ('A', 'b', 1), ('B', 'c', 1)] for r in [0, 1]]}


def value(record):
    return Fraction(record['numerator'], record['denominator'])


def test_exact_hand_calculation_and_structural_na_weights():
    result = stats.summarize_population(population(), draws=100, seed=12)
    assert value(result['project_equal_primary']['line']['lower']) == Fraction(3, 4)
    assert value(result['module_equal_sensitivity']['line']['lower']) == Fraction(2, 3)
    assert value(result['project_equal_primary']['branch']['lower']) == Fraction(1, 2)
    assert result['project_equal_primary']['branch']['applicable_project_ids'] == ['A']
    assert result['arithmetic_direction'] == 'both_strictly_positive_lower'


def test_repeats_averaged_before_modules_and_bounds_remain_separate():
    p = population()
    p['cells'][0]['metrics']['line'] = bounded(-1, 2, 1)
    p['cells'][1]['metrics']['line'] = bounded(1, 2, 1)
    result = stats.summarize_population(p, draws=20, seed=12)
    assert value(result['project_equal_primary']['line']['lower']) == Fraction(3, 4)
    assert value(result['project_equal_primary']['line']['upper']) == Fraction(7, 8)
    boot = result['bootstrap']['metrics']['line']
    assert len(boot['lower']['distribution']) == len(boot['upper']['distribution']) == 20
    assert all(a <= b for a, b in zip(boot['lower']['distribution'], boot['upper']['distribution'], strict=True))


def test_undefined_draws_preserved_not_filtered_into_interval():
    result = stats.summarize_population(population(), draws=100, seed=12)
    branch = result['bootstrap']['metrics']['branch']
    assert branch['undefined_draws'] > 0
    assert branch['defined_draws'] + branch['undefined_draws'] == 100
    assert branch['lower']['distribution'].count(None) == branch['undefined_draws']
    assert branch['lower']['percentile_95_interval'] is None
    assert branch['upper']['percentile_95_interval'] is None
    assert result['bootstrap']['metrics']['line']['lower']['percentile_95_interval'] is not None


def test_zero_lower_is_not_positive_and_no_branches_is_structural_na():
    p = population()
    for row in p['cells']:
        row['metrics']['line'] = bounded(0, 1, 1)
        row['metrics']['branch'] = None
    for project in p['projects']:
        for module in project['modules']:
            module['universes']['branch'] = 0
    result = stats.summarize_population(p, draws=10, seed=12)
    assert result['project_equal_primary']['line']['arithmetic_direction'] == 'not_strictly_positive_lower'
    assert result['project_equal_primary']['branch']['status'] == 'structural_na'
    assert result['arithmetic_direction'] == 'not_both_strictly_positive_lower'
    assert result['bootstrap']['metrics']['branch']['undefined_draws'] == 10


@pytest.mark.parametrize('mutation', ['missing', 'extra', 'duplicate', 'null', 'bad_na', 'reversed',
                                      'zero_denominator', 'bool', 'outside', 'invalid_adaptive', 'evidence',
                                      'duplicate_project', 'duplicate_module', 'repeat', 'universe'])
def test_invalid_inputs_fail_closed(mutation):
    p = population()
    if mutation == 'missing':
        p['cells'].pop()
    elif mutation == 'extra':
        p['cells'][0]['repeat'] = 9
    elif mutation == 'duplicate':
        p['cells'].append(copy.deepcopy(p['cells'][0]))
    elif mutation == 'null':
        p['cells'][0]['metrics']['line'] = None
    elif mutation == 'bad_na':
        p['cells'][2]['metrics']['branch'] = bounded(0)
    elif mutation == 'reversed':
        p['cells'][0]['metrics']['line'] = bounded(1, 2, 0)
    elif mutation in {'zero_denominator', 'bool', 'outside'}:
        p['cells'][0]['metrics']['line']['lower'] = (
            ratio(0, 0) if mutation == 'zero_denominator' else ratio(True) if mutation == 'bool' else ratio(-2))
    elif mutation == 'invalid_adaptive':
        p['all_adaptive_valid'] = False
    elif mutation == 'evidence':
        p['evidence_status'] = 'incomplete'
    elif mutation == 'duplicate_project':
        p['projects'].append(copy.deepcopy(p['projects'][0]))
    elif mutation == 'duplicate_module':
        p['projects'][0]['modules'].append(copy.deepcopy(p['projects'][0]['modules'][0]))
    elif mutation == 'repeat':
        p['repeat_ids'] = [0, 0]
    else:
        p['projects'][0]['modules'][0]['universes']['line'] = True
    with pytest.raises(ValueError):
        stats.summarize_population(p, draws=10, seed=12)


def test_reproducibility_shared_metric_indices_and_independent_auxiliary_stream():
    p = population()
    for project in p['projects']:
        for module in project['modules']:
            module['universes']['branch'] = module['universes']['line']
    for cell in p['cells']:
        cell['metrics']['branch'] = copy.deepcopy(cell['metrics']['line'])
    data = {'schema_version': 1, 'populations': {'main': p, 'auxiliary': copy.deepcopy(p)}}
    a = stats.summarize(data, draws=100)
    b = stats.summarize(data, draws=100)
    assert a == b
    main = a['populations']['main']['bootstrap']
    aux = a['populations']['auxiliary']['bootstrap']
    assert main['indices_sha256'] != aux['indices_sha256']
    assert main['metrics']['line'] == main['metrics']['branch']
    assert main['spawn_key'] == [] and aux['spawn_key'] == [1]
    # Input order of rows never affects the predetermined project draw order.
    data['populations']['main']['cells'].reverse()
    assert stats.summarize(data, draws=100) == a


def test_production_fixed_scope_rejects_small_design():
    data = {'schema_version': 1, 'populations': {'main': population(), 'auxiliary': population()}}
    with pytest.raises(ValueError, match='scope'):
        stats.summarize(data, production=True)
    with pytest.raises(ValueError, match='settings'):
        stats.summarize(data, draws=50, production=True)


def test_production_cli_exact_scope_twenty_thousand_draws(tmp_path, monkeypatch):
    import json
    import sys
    def fixed(count, modules):
        p = {'evidence_status': 'complete', 'all_adaptive_valid': True, 'repeat_ids': [0, 1, 2],
             'projects': [], 'cells': []}
        for i in range(count):
            project = {'project_id': f'p{i}', 'modules': []}
            p['projects'].append(project)
            for j in range(modules):
                project['modules'].append({'module_id': f'm{j}', 'universes': {'line': 10, 'branch': 4}})
                for repeat in p['repeat_ids']:
                    p['cells'].append({'project_id': f'p{i}', 'module_id': f'm{j}', 'repeat': repeat,
                                       'metrics': {'line': bounded(1, 10, 2), 'branch': bounded(1, 4, 2)}})
        return p
    data = {'schema_version': 1, 'populations': {'main': fixed(12, 2), 'auxiliary': fixed(8, 1)}}
    source, output = tmp_path/'input.json', tmp_path/'output.json'
    source.write_text(json.dumps(data))
    monkeypatch.setattr(sys, 'argv', ['statistics', '--input', str(source), '--output', str(output)])
    stats.main()
    result = json.loads(output.read_text())
    main = result['populations']['main']
    assert main['cell_count'] == 72 and main['module_count'] == 24
    assert result['populations']['auxiliary']['cell_count'] == 24
    assert main['bootstrap']['indices_shape'] == [20000, 12]
    assert main['bootstrap']['metrics']['line']['lower']['percentile_95_interval'] == pytest.approx([.1, .1])
    assert main['project_equal_primary']['line']['lower'] == ratio(1, 10)
    assert 'arithmetic_only' in result['scope']
    with pytest.raises(ValueError, match='overwrite'):
        stats.main()
