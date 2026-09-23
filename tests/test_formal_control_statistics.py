"""Hand arithmetic, incomplete populations, NA and bounded-usage regressions."""
import copy
import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('control_stats', Path(__file__).parents[1] / 'scripts/formal-control-statistics.py')
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def fixture():
    plans, rows, edges = [], [], []
    # Project A has two modules; B has one: project != module weighting.
    for target, project, gain in [('a', 'A', 1), ('b', 'A', 3), ('c', 'B', 8)]:
        for repeat in range(3):
            for arm in ('C', 'T'):
                rid = f'{target}-{repeat}-{arm}'
                plans.append({'run_id': rid, 'runner_kind': 'engine', 'treatment': arm,
                              'target_id': target, 'project': project, 'repeat': repeat})
                covered = 1 + (gain if arm == 'T' else 0)
                rows.append({'run_id': rid, 'valid': True,
                             'coverage': {m: {'covered': covered, 'total': 10} for m in ('line', 'branch')},
                             'usage': {'calls': 1 if arm == 'C' else 2,
                                       'input_tokens': [2, 4] if arm == 'C' else [6, 8],
                                       'output_tokens': [1, 1], 'cost_usd': [0.1, 0.2]}})
            edges.append({'analysis': 'toy', 'control_run_id': f'{target}-{repeat}-C', 'treatment_run_id': f'{target}-{repeat}-T'})
    return {'runs': plans, 'controls': edges}, rows


def compute(expected, rows, **kw):
    return module.compute(expected, rows, bootstrap_reps=100, strict_production=False, **kw)


def test_known_arithmetic_and_orientation():
    e, r = fixture()
    out = compute(e, r)
    group = out['groups'][0]
    metric = group['metrics']['line.difference']
    assert metric['project_equal']['interval'] == pytest.approx([.5, .5])
    assert metric['module_equal']['interval'] == pytest.approx([.4, .4])
    assert group['metrics']['input_tokens.ratio_T_to_C']['project_equal']['interval'] == [1.5, 4]
    assert group['metrics']['calls.difference']['project_equal']['interval'] == [1, 1]
    assert group['batch_totals']['calls']['control_sum'] == [9, 9]
    assert group['batch_totals']['input_tokens']['treatment_sum'] == [54, 72]
    assert out['all_engine_usage']['total_tokens'] == [90, 126]
    assert group['modules']['a']['repeat_descriptives']['line']['difference']['endpoint_sample_sd'] == [0, 0]


def test_invalid_positive_universe_never_success_filtered():
    e, r = fixture()
    r[0]['valid'] = False
    for cov in r[0]['coverage'].values():
        cov['covered'] = None
    out = compute(e, r)['groups'][0]
    m = out['metrics']['line.difference']
    assert m['project_equal']['status'] == 'unresolved'
    assert m['cluster_sensitivity']['unresolved_draws'] > 0
    assert m['cluster_sensitivity']['endpoint_percentiles_2_5_97_5'] is None
    assert out['metrics']['calls.difference']['project_equal']['status'] == 'defined'


def test_structural_na_retained_in_draws():
    e, r = fixture()
    for row in r:
        if row['run_id'].startswith('c-'):
            row['coverage']['branch'] = {'covered': 0, 'total': 0}
    m = compute(e, r)['groups'][0]['metrics']['branch.difference']
    assert m['project_equal']['interval'] == pytest.approx([.2, .2])
    assert m['cluster_sensitivity']['structural_na_draws'] > 0
    assert m['cluster_sensitivity']['endpoint_percentiles_2_5_97_5'] is None
    assert m['module_status_counts']['structural_na'] == 1


def test_zero_denominator_not_epsilon_or_drop():
    e, r = fixture()
    for row in r:
        if row['run_id'].endswith('C'):
            row['usage']['input_tokens'] = [0, 2]
    out = compute(e, r)['groups'][0]
    assert out['modules']['a']['metrics']['input_tokens.ratio_T_to_C']['status'] == 'undefined_zero_denominator'
    assert out['metrics']['input_tokens.ratio_T_to_C']['project_equal']['interval'] is None


@pytest.mark.parametrize('problem', ['missing_row', 'duplicate', 'edge', 'universe', 'invalid_zero', 'nan', 'negative', 'reversed', 'calls'])
def test_reject_malformed(problem):
    e, r = fixture()
    if problem == 'missing_row':
        r.pop()
    elif problem == 'duplicate':
        r.append(copy.deepcopy(r[0]))
    elif problem == 'edge':
        e['controls'].pop()
    elif problem == 'universe':
        r[0]['coverage']['line']['total'] = 11
    elif problem == 'invalid_zero':
        r[0]['valid'] = False
        r[0]['coverage']['line']['covered'] = 0
    elif problem == 'calls':
        r[0]['usage']['calls'] = True
    else:
        r[0]['usage']['input_tokens'] = {'nan': [1, float('nan')], 'negative': [-1, 1], 'reversed': [2, 1]}[problem]
    with pytest.raises(ValueError):
        compute(e, r)


def test_cluster_reproducibility_and_not_repeat_resampling():
    e, r = fixture()
    a, b = compute(e, r), compute(e, r)
    assert a == b
    s = a['groups'][0]['metrics']['line.difference']['cluster_sensitivity']
    assert s['defined_draws'] == 100
    assert s['endpoint_percentiles_2_5_97_5']['lower_endpoint'] == pytest.approx([.2, .8])


def test_full_production_rejects_small_fixture():
    e, r = fixture()
    with pytest.raises(ValueError, match='target_metadata'):
        module.compute(e, r)


def test_ratios_use_repeat_sums_not_average_of_repeat_ratios():
    e, r = fixture()
    for row in r:
        repeat = int(row['run_id'].split('-')[1])
        value = [1, 9, 10][repeat]
        if row['run_id'].endswith('T') and repeat == 0:
            value += 1
        row['usage']['input_tokens'] = [value, value]
    out = compute(e, r)['groups'][0]
    assert out['metrics']['input_tokens.ratio_T_to_C']['project_equal']['interval'] == pytest.approx([21/20]*2)
    assert out['modules']['a']['repeat_descriptives']['input_tokens']['control']['endpoint_sample_sd'][0] == pytest.approx(4.932882862316247)


def test_all_structural_na_and_valid_empty_are_distinct():
    e, r = fixture()
    for row in r:
        row['coverage']['branch'] = {'covered': 0, 'total': 0}
        row['coverage']['line'] = {'covered': 0, 'total': 10}
    out = compute(e, r)['groups'][0]['metrics']
    assert out['branch.difference']['project_equal']['status'] == 'structural_na'
    assert out['branch.difference']['cluster_sensitivity']['structural_na_draws'] == 100
    assert out['line.difference']['project_equal']['interval'] == [0, 0]


@pytest.mark.parametrize('kwargs', [{'bootstrap_reps': 100}, {'seed': 7}])
def test_production_bootstrap_cannot_be_overridden(kwargs):
    e, r = fixture()
    with pytest.raises(ValueError, match='Production bootstrap'):
        module.compute(e, r, **kwargs)


def test_primary_project_order_and_independent_auxiliary_stream():
    import hashlib

    import numpy as np
    e, r = fixture()
    # Nonalphabetic declared project order; same mapping as primary adapter.
    e['target_metadata'] = {'c': {'project': 'B'}, 'a': {'project': 'A'}, 'b': {'project': 'A'}}
    for edge in e['controls']:
        edge['analysis'] = 'core'
    e['controls'] += [dict(edge, analysis='prompt_only') for edge in e['controls']]
    e['controls'] += [dict(edge, analysis='support') for edge in e['controls'] if edge['analysis'] == 'core']
    groups = {g['analysis']: g for g in compute(e, r)['groups']}
    main = groups['core']['bootstrap']
    assert main['project_order'] == ['B', 'A']
    assert groups['prompt_only']['bootstrap'] == main
    assert groups['support']['bootstrap']['spawn_key'] == [1]
    assert groups['support']['bootstrap']['indices_sha256'] != main['indices_sha256']
    for name, stream in [('core', ()), ('support', (1,))]:
        indices = np.random.Generator(np.random.PCG64(np.random.SeedSequence(module.SEED, spawn_key=stream))).integers(0, 2, size=(100, 2), dtype=np.int64)
        assert groups[name]['bootstrap']['indices_sha256'] == hashlib.sha256(indices.astype('<i8').tobytes()).hexdigest()
        assert groups[name]['bootstrap']['numpy_version'] == np.__version__
    # Reversing execution-order rows cannot change population index mapping.
    e['runs'].reverse()
    assert compute(e, list(reversed(r)))['groups'] == list(groups.values())
