"""V6 prompt-only reconstruction: genuine deletion and explicit original evidence."""
import ast

import pytest

from adaptive_testgen.context.adaptive import build_adaptive_context
from adaptive_testgen.schema import Target


def view(source, line, end=None):
    return build_adaptive_context(source, 'f', {Target('sut.py', line, end)}, path='sut.py')


def origins(result):
    return {r['original_line'] for r in result.metadata.get('statement_origins', []) if r['original_line'] is not None}


def test_structured_branch_keeps_output_definitions_and_deletes_sibling():
    source = 'def f(x):\n    if x:\n        out = 1\n    else:\n        out = 2\n    result = str(out)\n    return result\n'
    result = view(source, 3)
    assert result.metadata['proposal_used'] and 5 not in origins(result)
    assert {1, 2, 3, 6, 7} <= origins(result)
    assert result.metadata['renderer'].startswith('ast.unparse')
    assert result.metadata['line_map'] == [None] * len(result.text.splitlines())
    assert result.metadata['criterion_retention_verified']
    assert result.metadata['selected_source_tokens'] < result.metadata['full_source_tokens']


def test_guard_inversion_retains_predicate_provenance_and_original_headers():
    source = 'def f(x):\n    if x:\n        unrelated = 17\n    else:\n        result = 2\n    return result\n'
    result = view(source, 5)
    assert result.metadata['proposal_used']
    assert 'if not x:' in result.text
    assert 2 in result.metadata['retained_predicate_lines']
    assert 3 not in result.retained_lines and 4 not in result.retained_lines
    assert {5, 6} <= origins(result)
    ast.parse(result.text)


def test_loop_keeps_loop_carried_criterion_input_and_omits_unrelated_assignment():
    source = ('def f(xs):\n    count = 0\n    unused = 99\n    for x in xs:\n'
              '        scratch = 123\n        count += x\n        if count > 10:\n'
              '            return count\n    return count\n')
    result = view(source, 8)
    assert result.metadata['proposal_used']
    assert {2, 4, 6, 7, 8} <= origins(result)
    assert 3 not in origins(result) and 5 not in origins(result)


def test_output_direct_alias_mutation_remains_evidence():
    source = ('def f(flag):\n    values = []\n    alias = values\n    unrelated = 99\n'
              '    if flag:\n        alias.append(7)\n    return values\n')
    result = view(source, 6)
    assert result.metadata['proposal_used']
    assert {2, 3, 5, 6, 7} <= origins(result)
    assert 4 not in origins(result)


def test_opaque_try_kept_atomically_and_docstring_preserved():
    source = ('def f(x):\n    """Return the adjusted value; x must be numeric."""\n'
              '    junk = 4\n    try:\n        value = x + 1\n    except TypeError:\n'
              '        value = 0\n    return value\n')
    result = view(source, 5)
    assert result.metadata['proposal_used']
    assert ast.get_docstring(ast.parse(result.text).body[0]) == ast.get_docstring(ast.parse(source).body[0])
    assert {4, 5, 7, 8} <= origins(result)
    assert 3 not in origins(result)


def test_format_only_savings_are_rejected():
    source = 'def f(x):\n    # long helpful description irrelevant to statement deletion\n    return x + 1\n'
    result = view(source, 3)
    assert not result.metadata['proposal_used'] and result.text == source
    assert result.retained_lines == list(range(1, 4))


def test_complete_missing_statement_set_stays_original_full():
    source = 'def f(x):\n    """Keep docs."""\n    y = x + 1\n    return y\n'
    result = build_adaptive_context(source, 'f', {Target('sut.py', 3), Target('sut.py', 4)}, path='sut.py')
    assert result.text == source and not result.metadata['proposal_used']
    assert result.fallback_reason == 'all original statement regions missing'


@pytest.mark.parametrize('target', [Target('other.py', 3), Target('sut.py', 999)])
def test_mismatched_target_falls_back_truthfully(target):
    source = 'def f(x):\n    unused = 10\n    return x\n'
    result = build_adaptive_context(source, 'f', {target}, path='sut.py')
    assert result.text == source and not result.metadata['proposal_used']
    assert result.metadata['unresolved_targets']


def test_async_await_region_retained_with_origins():
    source = 'async def f(client):\n    unused = 10\n    answer = await client.fetch()\n    return answer\n'
    result = view(source, 3)
    assert result.metadata['proposal_used']
    assert {1, 3, 4} <= origins(result) and 2 not in origins(result)
    assert isinstance(ast.parse(result.text).body[0], ast.AsyncFunctionDef)


def test_keyword_alias_effect_is_kept_for_criterion_input():
    source = ('def f():\n    values = []\n    alias = values\n    unused = 100\n'
              '    update(target=alias)\n    if values:\n        return len(values)\n    return 0\n')
    result = view(source, 7)
    assert result.metadata['proposal_used']
    assert {2, 3, 5, 6, 7} <= origins(result)
    assert 4 not in origins(result)


def test_earlier_terminating_guard_is_not_erased_into_unconditional_suffix():
    source = ('def f(x):\n    if x < 0:\n        unrelated_log()\n        return -1\n'
              '    return x + 1\n')
    result = view(source, 5)
    assert result.metadata['proposal_used']
    assert {1, 2, 4, 5} <= origins(result) and 3 not in origins(result)
    assert 'if x < 0:' in result.text and 'return -1' in result.text


def test_positive_branch_destination_preserved_in_structured_view():
    source = ('def f(x):\n    unrelated = 9\n    if x:\n        value = 1\n'
              '    else:\n        value = 2\n    return value\n')
    # V7 explicit edges condition output evidence; each requested destination
    # and the joined return must survive, while the opposite definition may go.
    for destination, omitted in [(4, 6), (6, 4)]:
        result = view(source, 3, destination)
        assert result.metadata['proposal_used'] and 2 not in origins(result)
        assert {3, destination, 7} <= origins(result) and omitted not in origins(result)
        assert result.metadata['criterion_retention_verified']
    # A predicate line alone provides no edge constraint: retain both oracles.
    result = view(source, 3)
    assert {3, 4, 6, 7} <= origins(result)


def test_same_line_statements_fall_back_to_full_original():
    source = 'def f(x):\n    a = 1; b = 2\n    return x\n'
    result = view(source, 3)
    assert result.text == source and not result.metadata['proposal_used']
    assert result.fallback_reason == 'multiple statements on one line'


@pytest.mark.parametrize("source_line", [1, 3])
def test_unknown_positive_branch_destination_falls_back_as_unresolved(source_line):
    source = 'def f(x):\n    unrelated = 1\n    if x:\n        return 2\n    return 3\n'
    result = view(source, source_line, 999)
    assert result.text == source and not result.metadata['proposal_used']
    assert not result.metadata['criterion_retention_verified']
    assert any(r['reason'] == 'no_destination_source_region' for r in result.metadata['unresolved_targets'])


def test_positive_target_header_destination_and_negative_exit_are_supported():
    source = 'def f(x):\n    unrelated = 1\n    if x:\n        return 2\n    return 3\n'
    for end in [1, -1]:
        result = view(source, 3, end)
        assert result.metadata['criterion_retention_verified']
        assert result.metadata['proposal_used'] and 2 not in origins(result)
