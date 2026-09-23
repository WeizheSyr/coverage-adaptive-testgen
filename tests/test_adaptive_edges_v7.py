"""Criterion edges restrict evidence, never execution of the original program."""
import ast

import pytest

from adaptive_testgen.context.adaptive import build_adaptive_context
from adaptive_testgen.schema import Target


def view(source, targets):
    return build_adaptive_context(source, 'f', {Target('m.py', *t) for t in targets}, path='m.py')


@pytest.mark.parametrize(('destination','required','omitted'), [(3,'return x','heavy'), (5,'heavy','return x')])
def test_true_false_edge_preserves_predicate_and_only_selected_oracle(destination, required, omitted):
    source = 'def f(x):\n    if x < 0:\n        return x\n    else:\n        heavy = x * 2\n        return heavy\n'
    result = view(source, [(2,destination),(destination,None)])
    assert result.metadata['proposal_used'], result.metadata
    assert result.metadata['criterion_retention_verified']
    assert required in result.text and omitted not in result.text
    assert result.metadata['edge_evidence']['applied'][0]['destination'] == destination
    assert 2 in set(result.retained_lines) | set(result.metadata.get('retained_predicate_lines',[]))
    ast.parse(result.text)


def test_both_edges_and_line_only_predicate_remain_conservative():
    source = 'def f(x):\n    if x:\n        return 1\n    else:\n        return 2\n'
    for criteria in [[(2,3),(2,5)],[(2,None)],[(2,3),(2,None)]]:
        result = view(source,criteria)
        assert result.text == source
        assert not result.metadata['proposal_used']


def test_elif_preserves_each_requested_predicate_destination():
    source = 'def f(x):\n    if x < 0:\n        return -1\n    elif x == 0:\n        return 0\n    else:\n        unused = x * 2\n        return unused\n'
    result = view(source,[(2,4),(4,5),(5,None)])
    assert result.metadata['proposal_used'], result.metadata
    assert 'unused' not in result.text
    assert 'x < 0' in result.text and 'x == 0' in result.text
    assert 'return 0' in result.text
    assert result.metadata['criterion_retention_verified']


def test_join_uses_selected_definition_and_keeps_continuation_effect():
    source = 'def f(x):\n    if x:\n        values = [1]\n    else:\n        values = [2]\n    values.append(3)\n    return values\n'
    result = view(source,[(2,3),(3,None)])
    assert result.metadata['proposal_used'], result.metadata
    assert '[1]' in result.text and '[2]' not in result.text
    assert 'append(3)' in result.text and 'return values' in result.text


def test_prior_rejecting_guard_kept_when_reaching_later_edge():
    source = 'def f(x):\n    if x is None:\n        raise ValueError("missing")\n    if x < 0:\n        return -x\n    else:\n        unused = x * 100\n        return unused\n'
    result = view(source,[(4,5),(5,None)])
    assert result.metadata['proposal_used'], result.metadata
    assert 'raise ValueError' in result.text and 'x is None' in result.text
    assert 'unused' not in result.text


@pytest.mark.parametrize('source,criteria', [
    ('def f(xs):\n    for x in xs:\n        if x:\n            return x\n    return 0\n', [(3,4)]),
    ('def f(x):\n    if x:\n        try:\n            return x()\n        except Exception:\n            return 0\n    return 1\n', [(2,3)]),
])
def test_loop_and_opaque_regions_do_not_apply_edge_filter(source,criteria):
    result = view(source,criteria)
    evidence = result.metadata.get('unused_reduction_proposal',{}).get('edge_evidence') or result.metadata['edge_evidence']
    assert not evidence['applied']
    assert evidence['abstained']


def test_competing_line_target_vetoes_branch_exclusion():
    source = 'def f(x):\n    if x:\n        return 1\n    else:\n        y = 2\n        return y\n'
    result = view(source,[(2,3),(5,None)])
    assert result.text == source
    assert result.metadata['criterion_retention_verified']


def test_positive_unknown_and_negative_exit_do_not_guess_edges():
    source = 'def f(x):\n    if x:\n        return 1\n    return 0\n'
    for criteria in [[(2,999)],[(2,-1)]]:
        result = view(source,criteria)
        assert result.text == source
