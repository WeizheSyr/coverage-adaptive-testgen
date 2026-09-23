import importlib.util
from pathlib import Path

from adaptive_testgen.schema import ContextView, Target

spec = importlib.util.spec_from_file_location('compare_elimination', Path(__file__).parents[1] / 'scripts/compare-elimination.py')
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_rewritten_statement_count_uses_origins_not_rendered_lines():
    source = 'def f(x):\n    if x:\n        return 1\n    return 2\n'
    view = ContextView(text='def f(x):\n    pass\n', strategy='legacy_backward', source_hash='hash', retained_lines=[1, 2, 3, 4],
                       metadata={'renderer': 'ast.unparse', 'statement_origins': [{'original_line': 1}, {'original_line': None}]})
    result = module.statement_counts(source, 'f', view)
    assert result['original_ast_statements'] == 4
    assert result['retained_original_statement_heads'] == 1
    assert result['deleted_original_statement_heads'] == 3


def test_common_prompt_holds_historical_support_and_dependencies_constant():
    source = 'def f(x):\n    if x:\n        return 1\n    return 2\n'
    historical = {'support': 'shared support', 'dependency': 'shared dependencies', 'source': source}
    historical['content'] = 'Module: m\nTarget: f\nRemaining original targets: []\nModule/class support:\nshared support\nSource view:\n' + source + '\nDependency summary:\nshared dependencies'
    results = module.compare_state(source, 'f', {Target('m.py', 3)}, 'm.py', historical, ('full', 'cfg'))
    assert len({row['shared_support_tokens'] for row in results}) == 1
    assert len({row['shared_dependency_tokens'] for row in results}) == 1
    assert results[0]['common_prompt_token_retention_ratio'] == 1
    assert all(row['statement_counts']['original_ast_statements'] == 4 for row in results)


def test_branch_exit_is_not_an_omitted_source_line():
    view = ContextView(text='return 1', strategy='full', source_hash='hash', retained_lines=[3], metadata={'line_map': [3]})
    result = module.target_retention({Target('m.py', 3, -1)}, view)
    assert result['negative_exit_destinations'] == 1
    assert result['missing_target_source_lines'] == []
    assert result['positive_branch_destination_lines'] == 0


def test_merged_predicate_is_retained_without_verbatim_line_claim():
    view = ContextView(text='if a and b: return 1', strategy='legacy_backward', retained_lines=[1], source_hash='hash',
                       metadata={'line_map': [None], 'retained_predicate_lines': [1, 2], 'retained_target_seed_lines': [2]})
    result = module.target_retention({Target('m.py', 2)}, view)
    assert result['retained_criteria'] == 1
    assert result['missing_target_source_lines'] == [2]
    assert result['criterion_records'][0]['rewritten_predicate_retained']
