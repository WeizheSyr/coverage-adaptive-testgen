import ast
from hashlib import sha256

from adaptive_testgen.context.legacy import build_legacy_context
from adaptive_testgen.schema import Target


def test_backward_prunes_sibling_and_suffix_with_guard_inversion():
    source = 'def f(x):\n    if x:\n        result = 1\n    else:\n        result = 2\n    return result\n'
    view = build_legacy_context(source, 'f', {Target('m.py', 5)}, path='m.py')
    assert view.fallback_reason is None
    assert 'if not x:' in view.text
    assert 'result = 1' not in view.text
    assert 'return result' not in view.text
    assert view.metadata['original_statement_lines'] == [2, 3, 5, 6]
    assert view.metadata['retained_statement_lines'] == [2, 5]
    assert view.source_hash == sha256(source.encode()).hexdigest()
    assert all(line is None for line in view.metadata['line_map'])
    assert {r['original_line'] for r in view.metadata['statement_origins']} == {1, 2, 5}
    ast.parse(view.text)


def test_historical_bump_version_major_minor_guard_fragment():
    # Verbatim statement/guard fragment of archived flutils bump_version snapshot 0.
    # Archive entry SHA: 76b779e13f8bffc53aaecde09b5f9e8d6a3b81b66dec6313bd061ecf56f9dce1.
    # Function signature reduced here to isolate the branch mechanism, not dependency setup.
    source = '''def bump_version(bump_type, ver_info):
    if bump_type == _BUMP_VERSION_MAJOR:
        hold = [ver_info.major.num + 1, 0]
    elif bump_type in _BUMP_VERSION_MINORS:
        if bump_type == _BUMP_VERSION_MINOR:
            if ver_info.minor.pre_txt:
                hold = [ver_info.major.num, ver_info.minor.num]
'''
    view = build_legacy_context(source, 'bump_version', {Target('packages.py', 7)}, path='packages.py')
    assert 'if not bump_type == _BUMP_VERSION_MAJOR and bump_type in _BUMP_VERSION_MINORS:' in view.text
    assert 'ver_info.major.num + 1' not in view.text
    assert view.metadata['rewrites'][0]['kind'] == 'merge_elif_guard'
    assert len(list(ast.walk(ast.parse(view.text)))) < len(list(ast.walk(ast.parse(source))))


def test_multiline_expressions_are_preserved_and_class_support_available():
    source = '''from math import sqrt
class C:
    def __init__(self):
        self.scale = 2
    def f(self, x):
        value = (
            sqrt(x)
            * self.scale
        )
        return value
'''
    view = build_legacy_context(source, 'C.f', {Target('m.py', 8)}, path='m.py')
    assert 'sqrt(x) * self.scale' in view.text
    assert 'self.scale = 2' in view.metadata['support_context']
    assert 'from math import sqrt' in view.metadata['support_context']
    assert view.metadata['resolved_targets'][0]['statement'] == 6
    assert view.retained_lines == [5, 6, 7, 8, 9]


def test_loop_break_and_exit_branch_keep_original_seed_coordinates():
    source = 'def f(xs):\n    for x in xs:\n        if x:\n            break\n    return 0\n'
    view = build_legacy_context(source, 'f', {Target('m.py', 3, 4)}, path='m.py')
    assert 'break' in view.text
    assert 'return 0' not in view.text
    assert view.metadata['seed_lines'] == [3, 4]
    exit_view = build_legacy_context(source, 'f', {Target('m.py', 3, -1)}, path='m.py')
    assert exit_view.metadata['seed_lines'] == [3]
    ast.parse(exit_view.text)


def test_unsupported_and_unresolved_fail_closed_to_original():
    source = 'async def f(x):\n    return await x\n'
    view = build_legacy_context(source, 'f', {Target('m.py', 3)}, path='m.py')
    assert 'async function' in view.fallback_reason
    assert view.text == source
    for missing in [set(), {Target('other.py', 3)}, {Target('m.py', 99)}]:
        view = build_legacy_context(source, 'f', missing, path='m.py')
        assert view.fallback_reason
        assert view.text == source


def test_empty_loop_synthetic_pass_not_counted_as_original_statement():
    source = 'def f(xs):\n    for x in xs:\n        if x:\n            break\n    return 0\n'
    view = build_legacy_context(source, 'f', {Target('m.py', 2, -1)}, path='m.py')
    assert 'pass' in view.text
    assert view.metadata['retained_statement_lines'] == [2]
    assert any(row['kind'] == 'Pass' and row['original_line'] is None
               for row in view.metadata['statement_origins'])


def test_try_and_comprehension_are_opaque_without_disabling_branch_elimination():
    source = """def f(xs, flag):
    try:
        values = [x + 1 for x in xs]
    except ValueError:
        values = []
    if flag:
        chosen = values
    else:
        chosen = [0]
    return chosen
"""
    view = build_legacy_context(source, 'f', {Target('m.py', 9)}, path='m.py')
    assert view.fallback_reason is None
    assert 'try:' in view.text and 'except ValueError:' in view.text
    assert 'values = [x + 1 for x in xs]' in view.text
    assert 'chosen = values' not in view.text
    assert view.metadata['opaque_constructs'] == ['ListComp', 'Try']
    assert {2, 3, 5} <= set(view.metadata['retained_statement_lines'])
    ast.parse(view.text)


def test_merged_guard_preserves_original_predicate_seed_identity():
    source = 'def f(x, y):\n    if x:\n        a = 1\n    elif y:\n        a = 2\n'
    view = build_legacy_context(source, 'f', {Target('m.py', 2), Target('m.py', 5)}, path='m.py')
    assert 'if not x and y:' in view.text
    assert 2 not in view.metadata['retained_statement_lines']
    assert 2 in view.metadata['retained_predicate_lines']
    assert view.metadata['retained_target_seed_lines'] == [2, 5]


def test_decision_only_target_cannot_disappear_after_empty_branch_pruning():
    source = 'def f(x):\n    prior = 1\n    if x:\n        return 1\n    return 0\n'
    view = build_legacy_context(source, 'f', {Target('m.py', 3, -1)}, path='m.py')
    assert view.fallback_reason == 'legacy reconstruction would discard a target predicate'
    assert view.text == source


def test_empty_body_fallback_is_full_not_partial_cfg_reference():
    source = 'def f(x, y):\n    if x:\n        return 1\n    else:\n        if y:\n            return 2\n'
    view = build_legacy_context(source, 'f', {Target('m.py', 5)}, path='m.py')
    assert view.fallback_reason == 'legacy reconstruction would remove every body statement'
    assert view.text == source
    assert view.retained_lines == list(range(1, 7))
    assert view.metadata['line_map'] == list(range(1, 7))
    assert view.metadata['retained_statement_lines'] == view.metadata['original_statement_lines']


def test_positive_branch_destination_inside_opaque_region_has_recorded_owner():
    source = 'def f(flag):\n    if flag:\n        return 1\n    try:\n        result = 2\n    except ValueError:\n        result = 3\n    return result\n'
    view = build_legacy_context(source, 'f', {Target('m.py', 2, 5)}, path='m.py')
    assert view.metadata['resolved_targets'][0]['destination_statement'] == 4
    assert view.metadata['seed_lines'] == [2, 4]
    assert 'result = 2' in view.text and 'result = 3' in view.text
