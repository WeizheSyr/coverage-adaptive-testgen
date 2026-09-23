"""Hand-computable project weighting and missing-evidence cases for formal inference."""
from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location('formal_analysis', Path(__file__).parents[1] / 'scripts/analyze-formal-core.py')
assert _spec and _spec.loader
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
summarize = _module.summarize


def rows(project, module, adaptive=50, full=100, branch=10, difference=0):
    return [dict(project=project, module=module, qualname=None, strategy=strategy,
                 repeat=repeat, run_id=f'{project}-{module}-{strategy}-{repeat}',
                 coverage_universe_sha256=f'{project}-{module}', known_input_tokens=inputs,
                 unknown_input_bound=0, unknown_requests=0, valid=True,
                 coverage_denominators={'line': 10, 'branch': branch},
                 coverage_status={'line': 'observed', 'branch': 'observed' if branch else 'structural_na'},
                 coverage={'line': .9 + (difference if strategy == 'adaptive' else 0),
                           'branch': (.9 + (difference if strategy == 'adaptive' else 0)) if branch else None})
            for strategy, inputs in [('adaptive', adaptive), ('full', full)] for repeat in range(3)]


def test_project_weights_and_structural_na_are_metric_specific():
    gate = {'runs': rows('a', '1', difference=-.02) + rows('a', '2', difference=-.02)
            + rows('b', '1', adaptive=100, difference=.04) + rows('b', '2', adaptive=100, branch=0, difference=.04)}
    out = summarize(gate, draws=1000)
    assert out['input']['known_only_ratio'] == .75
    # Branch projects equal: (-2 + 4)/2 = +1pp, not module pooled zero.
    assert out['coverage']['branch']['difference_pp'] == pytest.approx(1)
    assert out['coverage']['branch']['undefined_bootstrap_draws'] == 0
    assert out['projects'][1]['coverage']['branch']['applicable_modules'] == 1


def test_unknown_usage_envelope_and_whole_project_repeats():
    gate = {'runs': rows('a', '1')}
    for r in gate['runs']:
        if r['strategy'] == 'adaptive':
            r['unknown_input_bound'] = 20
            r['unknown_requests'] = 1
    out = summarize(gate, draws=25)
    assert out['input']['usage_bounds'] == [.5, .7]
    assert out['input']['interval'] == [.5, .7]
    assert out['input']['interval_kind'] == 'sampling_and_usage_envelope'
    assert out['joint_success']
    assert out['bootstrap'] == summarize(gate, draws=25)['bootstrap']


def test_zero_denominator_unresolved_even_with_unknown_bound():
    gate = {'runs': rows('a', '1', full=0)}
    for r in gate['runs']:
        if r['strategy'] == 'full':
            r['unknown_input_bound'] = 100
            r['unknown_requests'] = 1
    out = summarize(gate, draws=10)
    assert out['input']['status'] == 'undefined_zero_denominator'
    assert not out['joint_success']


def test_invalid_positive_coverage_not_filtered():
    gate = {'runs': rows('a', '1') + rows('b', '1')}
    gate['runs'][0]['valid'] = False
    out = summarize(gate, draws=20)
    assert out['coverage']['line']['status'] == 'unresolved_missing_coverage'
    assert out['coverage']['line']['interval'] is None
    assert not out['joint_success']
    assert out['project_count'] == 2


def test_all_na_draws_are_retained_not_redrawn():
    gate = {'runs': rows('a', '1', branch=0) + rows('b', '1')}
    out = summarize(gate, draws=1000)
    assert out['coverage']['branch']['undefined_bootstrap_draws'] > 0
    assert out['coverage']['branch']['interval'] is None
    assert not out['joint_success']


def test_all_structural_na_metric_does_not_invent_coverage():
    out = summarize({'runs': rows('a', '1', branch=0)}, draws=10)
    assert out['coverage']['branch']['status'] == 'structural_na'
    assert out['coverage']['branch']['interval'] is None
    assert out['joint_success']


def test_strict_thresholds_and_missing_or_duplicate_cells():
    gate = {'runs': rows('a', '1', adaptive=100)}
    assert not summarize(gate, draws=10)['joint_success']
    duplicate = copy.deepcopy(gate)
    duplicate['runs'].append(duplicate['runs'][0])
    with pytest.raises(ValueError, match='Duplicate'):
        summarize(duplicate)
    missing = copy.deepcopy(gate)
    missing['runs'].pop()
    with pytest.raises(ValueError, match='Missing'):
        summarize(missing)
    changed = copy.deepcopy(gate)
    changed['runs'][0]['coverage_universe_sha256'] = 'changed'
    with pytest.raises(ValueError, match='universe'):
        summarize(changed)


def test_unknown_usage_count_cannot_disguise_bounds():
    gate = {'runs': rows('a', '1')}
    gate['runs'][0]['unknown_input_bound'] = 20
    with pytest.raises(ValueError, match='Unknown count'):
        summarize(gate)
