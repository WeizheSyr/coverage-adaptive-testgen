"""Retain demanded predicates when selected-edge pruning empties their suites."""
import ast

import pytest

from adaptive_testgen.context.adaptive import build_adaptive_context
from adaptive_testgen.schema import Target


def view(source, criteria, qualname='f'):
    return build_adaptive_context(source, qualname,
        {Target('m.py', line, end) for line, end in criteria}, path='m.py')


def test_false_edge_empty_suite_keeps_predicate_and_original_oracle():
    source = 'def f(x):\n    if x:\n        result = x + 100\n        return result\n    raise KeyError(x)\n'
    result = view(source, [(2, 5), (5, None)])
    assert result.fallback_reason is None
    assert result.metadata['criterion_retention_verified']
    assert 'if x:' in result.text and 'raise KeyError(x)' in result.text
    assert 'omitted branch; original behavior unspecified' in result.text
    assert 'result =' not in result.text
    assert set(result.metadata['retained_statement_lines']) == {1, 2, 5}
    placeholder = next(r for r in result.metadata['statement_origins'] if r['kind'] == 'Pass')
    assert placeholder['original_line'] is None
    assert result.metadata['selected_source_tokens'] < result.metadata['full_source_tokens']
    assert ast.dump(ast.parse(result.text).body[0].body[0].test) == ast.dump(ast.Name(id='x', ctx=ast.Load()))


@pytest.mark.parametrize('criteria', [[(2, 3)], [(2, 3), (2, 5)], [(2, None)]])
def test_true_both_edges_and_line_only_preserve_required_original_behavior(criteria):
    source = 'def f(x):\n    if x:\n        result = x + 100\n        return result\n    raise KeyError(x)\n'
    result = view(source, criteria)
    assert result.metadata['criterion_retention_verified']
    assert 'result = x + 100' in result.text and 'return result' in result.text
    if criteria != [(2, 3)]:
        assert 'raise KeyError(x)' in result.text
    assert 'omitted branch' not in result.text


def test_actual_codetiming_stdev_false_edge_fixture():
    # V7 runs35ddd7...,684f57...,f85c4f... all requested original74→77.
    source = ('class Timers:\n' + '\n' * 70 +
        '    def stdev(self, name: str) -> float:\n'
        '        """Standard deviation of timings"""\n'
        '        if name in self._timings:\n'
        '            value = self._timings[name]\n'
        '            return statistics.stdev(value) if len(value) >= 2 else math.nan\n'
        '        raise KeyError(name)\n')
    result = view(source, [(74, 77), (77, None)], 'Timers.stdev@72')
    assert result.fallback_reason is None
    assert result.metadata['criterion_retention_verified']
    assert 'name in self._timings' in result.text and 'raise KeyError(name)' in result.text
    assert 'statistics.stdev' not in result.text
    assert result.metadata['proposed_deleted_statement_heads'] == 2
    assert {74, 77} <= set(result.retained_lines)


def test_actual_pysnooper_subclasshook_false_edge_fixture():
    # Five V7 contexts target original30→32; keep descriptor and identity guard.
    source = ('class WritableStream:\n' + '\n' * 26 +
        '    @classmethod\n'
        '    def __subclasshook__(cls, C):\n'
        '        if cls is WritableStream:\n'
        "            return _check_methods(C, 'write')\n"
        '        return NotImplemented\n')
    result = view(source, [(30, 32), (32, None)], 'WritableStream.__subclasshook__@29')
    assert result.fallback_reason is None
    assert '@classmethod' in result.text and 'cls is WritableStream' in result.text
    assert 'return NotImplemented' in result.text and '_check_methods' not in result.text
    assert result.metadata['proposed_deleted_statement_heads'] == 1
    assert {30, 32} <= set(result.retained_lines)


def test_nested_empty_guard_and_multiline_condition_keep_original_coordinates():
    source = ('def f(x, y):\n'
        '    if x:\n'
        '        if (\n'
        '            y is not None\n'
        '            and len(y) > 3\n'
        '        ):\n'
        '            result = y + y\n'
        '            return result\n'
        '        raise ValueError(y)\n'
        '    return None\n')
    result = view(source, [(3, 9), (9, None)])
    assert result.metadata['proposal_used']
    assert result.metadata['criterion_retention_verified']
    assert 'if x:' in result.text and 'y is not None and len(y) > 3' in result.text
    assert 'raise ValueError(y)' in result.text
    assert {3, 4, 5, 6, 9} <= set(result.retained_lines)
    ast.parse(result.text)


def test_loop_edge_not_reinterpreted_as_direct_if_edge():
    source = 'def f(xs):\n    for x in xs:\n        if x:\n            return x\n    return None\n'
    result = view(source, [(3, 2)])
    evidence = result.metadata.get('unused_reduction_proposal', {}).get('edge_evidence') or result.metadata['edge_evidence']
    assert not evidence['applied']
    assert 'return x' in result.text and 'return None' in result.text


def test_unknown_destination_still_falls_back_and_no_format_only_reduction():
    source = 'def f(x):\n    if x:\n        return 1\n    return 0\n'
    result = view(source, [(2, 999)])
    assert result.text == source and result.fallback_reason
    result = view(source, [(2, 3), (2, 4)])
    assert result.text == source and not result.metadata['proposal_used']
    result = view(source, [(2, 4)])
    assert result.text == source and result.fallback_reason == 'no source token saving'
    assert result.metadata['unused_reduction_proposal']['deleted_statement_heads'] == 1
