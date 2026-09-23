"""Accounting identities and exact source-only replacement, not efficacy tests."""
import ast
import copy
import importlib.util
from pathlib import Path

import pytest

from adaptive_testgen.schema import ContextView


def test_anchor_exposure_restores_deleted_statement_without_double_counting():
    source = 'def f(x):\n    if x:\n        value = (\n            10\n        )\n        return value\n    return 0\n'
    text = 'def f(x):\n    return 0\n'
    view = ContextView(text, 'adaptive', [1, 7], m.digest(source), metadata={
        'renderer': 'ast.unparse', 'statement_origins': [{'original_line': 1}, {'original_line': 7}]})
    row = m.decompose(source, 'f', view, {'4': '            10', '7': '    return 0'})
    assert row['anchor_exposed_statement_heads'] == [3, 7]
    assert row['deleted_original_statement_heads'] == 3
    assert row['source_plus_anchors_deleted_heads'] == 2
    assert row['source_plus_anchors_retained_heads'] == 3
    with pytest.raises(ValueError, match='differs from original'):
        m.decompose(source, 'f', view, {'4': 'wrong'})

spec = importlib.util.spec_from_file_location('decompose', Path(__file__).parents[1]/'scripts/decompose-elimination-tokens.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_ast_decomposition_preserves_semantics_and_signed_identity():
    source = '# verbose source comment\ndef choose(x):\n    if x:\n        return 1\n    return 2\n'
    text = ast.unparse(ast.parse('def choose(x):\n    return 2\n'))+'\n'
    view = ContextView(text, 'adaptive', [2, 5], m.digest(source), metadata={
        'renderer':'ast.unparse', 'statement_origins':[{'original_line':2}, {'original_line':5}]})
    row = m.decompose(source, None, view)
    t = row['source_tokens']
    assert row['status'] == 'ast_reduced'
    assert row['AST_F_equality_verified']
    assert t['R']-t['E'] == t['applied_format_reduction']+t['applied_structure_reduction']
    assert row['deleted_original_statement_heads'] == 2
    # Negative formatting/structure contributions must survive accounting.
    assert m.components(10, 15, 8, 'ast_reduced')['applied_format_reduction'] == -5
    assert m.components(15, 10, 12, 'ast_reduced')['applied_structure_reduction'] == -2


def test_actual_full_fallback_does_not_claim_unused_formatter():
    source = '# comments matter for token cost\ndef f( x ):\n    return x\n'
    full = m.build_context(source, None, set(), 'full')
    full.fallback_reason = 'no saving'
    row = m.decompose(source, None, full)
    assert row['texts']['F'] != row['texts']['R']
    assert row['status'] == 'full_unchanged'
    assert row['source_tokens']['applied_format_reduction'] == 0
    assert row['source_tokens']['applied_structure_reduction'] == 0
    assert row['source_tokens']['formatter_applied'] is False


def test_non_ast_reduction_is_explicitly_unsupported_and_scoped_ast_is_valid():
    source = 'def outer(x):\n    return x\n\ndef second():\n    return 3\n'
    view = ContextView('def outer(x):\n    ...\n','cfg',[1],m.digest(source))
    row = m.decompose(source,'outer',view)
    assert row['status'] == 'unsupported_non_ast_reduced'
    assert row['source_tokens']['applied_structure_reduction'] is None
    assert 'second' not in row['texts']['F']


def test_exact_payload_substitution_preserves_history_system_tools_and_source_text():
    context = {'support':'HELPER','source':'OLD','dependency':'DEPENDENCY',
               'content':'HEADER\nModule/class support:\nHELPER\nSource view:\nOLD\nDependency summary:\nDEPENDENCY'}
    payload = {'input':[{'role':'system','content':'SYS'}, {'role':'user','content':context['content']},
                        {'role':'assistant','content':'FAILED TEST'}, {'role':'user','content':'repair feedback'}],
               'tools':[{'name':'inspect'}], 'temperature':0}
    original = copy.deepcopy(payload)
    texts = {'R':'ORIGINAL','F':'FORMATTED','E':'REDUCED'}
    result = m.substitute(payload,context,texts)
    assert payload == original
    assert result['active_message_position'] == 1
    for label in texts:
        expected = copy.deepcopy(payload)
        expected['input'][1]['content'] = context['content'].replace('\nOLD\n','\n'+texts[label]+'\n')
        assert result['measurements'][label]['tokens'] == m.tokens(m.json.dumps(expected,sort_keys=True))
    with pytest.raises(ValueError,match='boundaries'):
        m.substitute(payload,{**context,'source':'wrong'},texts)


def test_special_token_literals_are_regular_source_data():
    source = 'x = "<|endoftext|>"\n'
    row = m.decompose(source,None,m.build_context(source,None,set(),'full'))
    assert row['source_tokens']['total_reduction'] == 0


def test_actual_mode_requires_exact_sent_source_and_payload_identity():
    context = {'support':'HELPER','source':'SENT','dependency':'DEP',
               'content':'Module/class support:\nHELPER\nSource view:\nSENT\nDependency summary:\nDEP'}
    payload = {'input':[{'role':'user','content':context['content']}], 'store':False}
    with pytest.raises(ValueError,match='Actual E differs'):
        m.substitute(payload,context,{'R':'R','F':'F','E':'DIFFERENT'},actual=True)
    result = m.substitute(payload,context,{'R':'R','F':'F','E':'SENT'},actual=True)
    assert result['actual_E_payload_equality_verified'] is True
    assert result['measurements']['E']['serialized_sha256'] == result['actual_serialized_sha256']


def test_request_weights_exclude_ambiguous_linkage_and_report_exclusions():
    requests = [
        {'run_id':'run','active_context_index':2,'match_status':'exact_unique',
         'context_indices_in_history':[[2],[2],[2,3]]},
        {'run_id':'run','active_context_index':2,'match_status':'ambiguous',
         'context_indices_in_history':[[2],[2,3]]},
        {'run_id':'other','active_context_index':2,'match_status':'exact_unique',
         'context_indices_in_history':[[2]]},
    ]
    assert m.request_weights(requests,'run',2) == {
        'active_request_count':1,'history_occurrence_count':2,
        'excluded_ambiguous_active_request_count':1,'excluded_ambiguous_history_occurrence_count':1}
