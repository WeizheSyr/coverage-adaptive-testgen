"""Exact omission annotation accounting, independent of model outcomes."""
import copy
import importlib.util
from pathlib import Path

import pytest

from adaptive_testgen.schema import ContextView

spec = importlib.util.spec_from_file_location(
    'annotation_decomposition', Path(__file__).parents[1] / 'scripts/decompose-elimination-tokens.py'
)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
SOURCE = 'def f(x):\n    if x:\n        return 1\n    return 2\n'
G = 'def f(x):\n    if x:\n        pass\n    return 2\n'
E = G.replace('pass', 'pass  # omitted branch; original behavior unspecified')


def view(text=E):
    return ContextView(text, 'adaptive', [1, 2, 4], m.digest(SOURCE), metadata={
        'renderer': 'ast.unparse', 'omitted_branch_placeholder_lines': [3],
        'statement_origins': [
            {'rendered_line': 1, 'kind': 'FunctionDef', 'original_line': 1},
            {'rendered_line': 2, 'kind': 'If', 'original_line': 2},
            {'rendered_line': 3, 'kind': 'Pass', 'original_line': None},
            {'rendered_line': 4, 'kind': 'Return', 'original_line': 4},
        ]})


def test_explicit_annotation_cost_and_old_equation_both_hold():
    row = m.decompose(SOURCE, None, view())
    t, rendering = row['source_tokens'], row['source_rendering']
    assert row['texts']['G'] == G
    assert rendering['applied_annotation_G_minus_E'] < 0
    assert t['applied_structure_reduction'] == (
        rendering['applied_pruning_guard_rewrite_F_minus_G']
        + rendering['applied_annotation_G_minus_E'])
    assert t['R'] - t['E'] == t['applied_format_reduction'] + t['applied_structure_reduction']
    assert row['deleted_original_statement_heads'] == 1


def test_old_ast_has_no_annotation_cost():
    v = view(G)
    v.metadata['omitted_branch_placeholder_lines'] = []
    row = m.decompose(SOURCE, None, v)
    assert row['texts']['G'] == row['texts']['E']
    assert row['source_rendering']['applied_annotation_G_minus_E'] == 0


@pytest.mark.parametrize('corruption', ['undeclared', 'credited', 'missing_origin', 'wrong_comment', 'duplicate', 'wrong_line'])
def test_invalid_or_unattributed_comments_rejected(corruption):
    v = view()
    if corruption == 'undeclared':
        v.metadata['omitted_branch_placeholder_lines'] = []
    elif corruption == 'credited':
        v.metadata['statement_origins'][2]['original_line'] = 3
    elif corruption == 'missing_origin':
        del v.metadata['statement_origins'][2]['original_line']
    elif corruption == 'wrong_comment':
        v.text = E.replace('unspecified', 'unchanged')
    elif corruption == 'duplicate':
        v.metadata['omitted_branch_placeholder_lines'] = [3, 3]
    else:
        v.metadata['omitted_branch_placeholder_lines'] = [0]
    with pytest.raises(AssertionError):
        m.decompose(SOURCE, None, v)


def test_complete_payload_identity_and_signed_annotation_cost():
    row = m.decompose(SOURCE, None, view())
    context = {'source': E, 'dependency': 'DEP', 'support': '',
               'content': 'HEADER\nModule/class support:\n\nSource view:\n' + E + '\nDependency summary:\nDEP'}
    payload = {'input': [{'role': 'user', 'content': context['content']}], 'store': False}
    before = copy.deepcopy(payload)
    result = m.substitute(payload, context, row['texts'], actual=True)
    assert payload == before
    assert result['actual_E_payload_equality_verified']
    values = result['measurements']
    assert values['E']['serialized_sha256'] == result['actual_serialized_sha256']
    assert values['G']['tokens'] - values['E']['tokens'] < 0
    assert values['F']['tokens'] - values['E']['tokens'] == (
        values['F']['tokens'] - values['G']['tokens'] + values['G']['tokens'] - values['E']['tokens'])
