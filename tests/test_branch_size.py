import ast
from hashlib import sha256

import pytest

from adaptive_testgen.context import build_context
from adaptive_testgen.evaluation.branch_size import measure_branch_size
from adaptive_testgen.schema import ContextView, Target

SOURCE = 'def f(x):\n    if x:\n        return 1\n    return 0\n'
UNIVERSE = {Target('m.py', 2, 3), Target('m.py', 2, 4)}


def measure(view, source=SOURCE, universe=None, requested=None, anchors=None):
    return measure_branch_size(source, 'f', view, UNIVERSE if universe is None else universe,
                               set() if requested is None else requested, path='m.py', anchors=anchors)


def rendered(text, origins, source=SOURCE, **metadata):
    return ContextView(text, 'adaptive', [], sha256(source.encode()).hexdigest(),
                       metadata={'renderer': 'ast.unparse', 'statement_origins': origins, **metadata})


def origin(line, kind):
    return {'original_line': line, 'kind': kind}


def test_full_and_formatted_views_keep_original_alternatives():
    full = build_context(SOURCE, 'f', UNIVERSE, 'full', path='m.py')
    assert measure(full, requested=UNIVERSE)['requested_retention']['rate'] == 1
    origins = [origin(n.lineno, type(n).__name__) for n in ast.walk(ast.parse(SOURCE)) if isinstance(n, ast.stmt)]
    formatted = rendered(ast.unparse(ast.parse(SOURCE)), origins)
    assert measure(formatted)['source_only']['alternatives'] == 2


def test_removed_if_and_anchor_restore_all_alternatives_not_only_endpoint():
    view = rendered('def f(x):\n    return 0', [origin(1, 'FunctionDef'), origin(4, 'Return')])
    report = measure(view, requested=UNIVERSE, anchors={'2': '    if x:'})
    assert report['source_only']['alternatives'] == 0
    assert report['source_and_anchors']['alternatives'] == 2
    assert report['requested_retention']['retained_count'] == 1


@pytest.mark.parametrize('rewrite', ['invert_guard', 'merge_elif_guard'])
def test_rewritten_predicate_keeps_original_identity(rewrite):
    view = rendered('def f(x):\n    if not x:\n        return 0',
                    [origin(1, 'FunctionDef'), origin(None, 'If'), origin(4, 'Return')],
                    rewrites=[{'kind': rewrite, 'original_lines': [2]}])
    assert measure(view)['source_only']['alternatives'] == 2


def test_empty_if_synthetic_pass_does_not_remove_decision_or_invent_destination():
    view = rendered('def f(x):\n    if x:\n        pass',
                    [origin(1, 'FunctionDef'), origin(2, 'If'), origin(None, 'Pass')])
    report = measure(view, requested=UNIVERSE)
    assert report['source_only']['alternatives'] == 2
    assert report['requested_retention']['retained_count'] == 0


@pytest.mark.parametrize('source, site, end', [
    ('def f(x):\n    while x:\n        x -= 1\n    return x\n', 2, 3),
    ('def f(x):\n    try:\n        return x()\n    except Exception:\n        return 0\n', 2, 3),
])
def test_loop_and_opaque_full_source(source, site, end):
    targets = {Target('m.py', site, end)}
    view = build_context(source, 'f', targets, 'full', path='m.py')
    assert measure(view, source, targets, targets)['source_only']['alternatives'] == 1


def test_multiline_partial_anchor_retains_decision_but_not_full_criterion():
    source = 'def f(x):\n    if (x\n        and x > 0):\n        return 1\n    return 0\n'
    targets = {Target('m.py', 2, 4)}
    view = rendered('def f(x):\n    return 0', [origin(1, 'FunctionDef'), origin(5, 'Return')], source)
    report = measure(view, source, targets, targets, {'2': '    if (x', '4': '        return 1'})
    assert report['source_and_anchors']['alternatives'] == 1
    assert report['requested_retention']['retained_count'] == 0


def test_unmapped_provenance_conservatively_retained_without_retention_credit():
    view = ContextView('', 'unknown', [], sha256(SOURCE.encode()).hexdigest())
    report = measure(view, requested=UNIVERSE)
    assert report['source_only']['alternatives'] == 2
    assert report['ambiguities'] and report['requested_retention']['retained_count'] == 0


def test_negative_exit_identity_is_symbolic_not_abs_line():
    targets = {Target('m.py', 2, -1)}
    view = build_context(SOURCE, 'f', targets, 'full', path='m.py')
    report = measure(view, universe=targets, requested=targets)
    item = report['requested_retention']['branches'][0]
    assert item['status'] == 'retained' and item['symbolic_exit_evidence'] == 'unknown'
    assert item['positive_destination_evidence'] is None


def test_no_branches_is_na_and_invalid_source_or_anchor_rejected():
    view = build_context(SOURCE, 'f', set(), 'full', path='m.py')
    assert measure(view, universe=set())['source_only']['alternative_reduction_rate'] is None
    with pytest.raises(ValueError, match='Anchor'):
        measure(view, anchors={'2': 'if other:'})
    view.source_hash = 'wrong'
    with pytest.raises(ValueError, match='hash'):
        measure(view)


def test_multiline_continuation_alone_still_exposes_decision():
    source = 'def f(x):\n    if (x\n        and x > 0):\n        return 1\n    return 0\n'
    targets = {Target('m.py', 2, 4)}
    view = rendered('def f(x):\n    return 0', [origin(1, 'FunctionDef'), origin(5, 'Return')], source)
    report = measure(view, source, targets, targets, {'3': '        and x > 0):'})
    assert report['source_and_anchors']['alternatives'] == 1
    assert report['requested_retention']['retained_count'] == 0
    assert report['ambiguities']


def test_merged_elif_restores_both_original_decision_sites():
    source = 'def f(x):\n    if x == 1:\n        return 1\n    elif x == 2:\n        return 2\n    return 0\n'
    targets = {Target('m.py', 2, 3), Target('m.py', 2, 4),
               Target('m.py', 4, 5), Target('m.py', 4, 6)}
    view = rendered('def f(x):\n    if not x == 1 and x == 2:\n        return 2',
                    [origin(1, 'FunctionDef'), origin(4, 'If'), origin(5, 'Return')], source,
                    rewrites=[{'kind': 'merge_elif_guard', 'original_lines': [2, 4]}])
    report = measure(view, source, targets)
    assert report['source_only']['decisions'] == 2
    assert report['source_only']['alternatives'] == 4


def test_denominator_is_universe_not_requested_subset():
    view = build_context(SOURCE, 'f', UNIVERSE, 'full', path='m.py')
    report = measure(view, requested={Target('m.py', 2, 3)})
    assert report['original']['alternatives'] == 2
    assert report['requested_retention']['total'] == 1


def test_body_only_match_anchor_is_not_predicate_exposure():
    source = 'def f(x):\n    match x:\n        case 1:\n            return 1\n        case _:\n            return 0\n'
    targets = {Target('m.py', 2, 4)}
    view = rendered('def f(x):\n    pass', [origin(1, 'FunctionDef'), origin(None, 'Pass')], source)
    report = measure(view, source, targets, targets, {'4': '            return 1'})
    assert report['source_and_anchors']['decisions'] == 0
    assert report['requested_retention']['retained_count'] == 0


def test_comments_and_blank_lines_are_not_required_predicate_evidence():
    source = 'def f(x):\n    if x:\n        # comment\n\n        return 1\n    return 0\n'
    targets = {Target('m.py', 2, 5)}
    view = rendered('def f(x):\n    return 0', [origin(1, 'FunctionDef'), origin(6, 'Return')], source)
    report = measure(view, source, targets, targets, {'2': '    if x:', '5': '        return 1'})
    assert report['requested_retention']['rate'] == 1


def test_trystar_body_anchor_is_not_header_exposure():
    source = 'def f(x):\n    try:\n        x()\n    except* Exception:\n        return None\n'
    targets = {Target('m.py', 2, 3)}
    view = rendered('def f(x):\n    pass', [origin(1, 'FunctionDef'), origin(None, 'Pass')], source)
    report = measure(view, source, targets, targets, {'3': '        x()'})
    assert report['source_and_anchors']['decisions'] == 0


def test_unicode_predicate_does_not_scan_into_later_if():
    source = 'def f(x):\n    if x == "é":\n        return 1\n    if x:\n        return 2\n    return 0\n'
    targets = {Target('m.py', 2, 3), Target('m.py', 4, 5)}
    view = rendered('def f(x):\n    return 0', [origin(1, 'FunctionDef'), origin(6, 'Return')], source)
    report = measure(view, source, targets, targets, {'3': '        return 1'})
    assert report['source_and_anchors']['decisions'] == 0
    assert report['requested_retention']['retained_count'] == 0
    full = build_context(source, 'f', targets, 'full', path='m.py')
    assert measure(full, source, targets, targets)['requested_retention']['rate'] == 1


def test_selected_span_includes_decorator_branch_universe():
    source = '@(dec if flag else other)\ndef f(x):\n    return x\n'
    targets = {Target('m.py', 1, 2)}
    view = build_context(source, 'f', targets, 'full', path='m.py')
    report = measure(view, source, targets)
    assert report['original']['alternatives'] == 1
    assert report['source_and_anchors']['alternatives'] == 1
