"""Focused contexts reconstruct rotations without inventing accepted coverage."""
import copy
import json

import pytest

from adaptive_testgen.evaluation.context_audit import reconstruct


def state():
    targets = [{'path': 'm.py', 'line': 2, 'end': 3}, {'path': 'm.py', 'line': 2, 'end': 4}]
    coverage = {'universe': targets, 'covered': []}
    context = {'view': {'text': 'source', 'metadata': {}},
               'dependencies': {'mode': 'prefetch', 'encoding': 'compact_json_v1', 'records': [], 'missing': []},
               'active_target': {'qualname': 'f', 'start_line': 1, 'end_line': 4},
               'target_encoding': 'compact_v2', 'requested_targets': targets,
               'coverage_snapshot': coverage, 'generation_round': 0, 'reason': 'initial'}
    rotated = copy.deepcopy(context)
    rotated.update(generation_round=2, reason='criterion_rotation', requested_targets=targets[1:])
    return {'config': {'target_file': 'm.py', 'qualname': None, 'criterion_policy': 'branch_focus'},
            'initial_coverage': coverage, 'contexts': [context, rotated],
            'candidates': [{'round': i, 'accepted': False, 'coverage_after': coverage} for i in range(2)]}


def test_rotation_without_gain_reconstructs_exact_selected_targets():
    result = reconstruct(state())
    assert [r['generation_round'] for r in result] == [0, 2]
    target_json = result[1]['content'].split('Remaining original targets: ', 1)[1].split('\n', 1)[0]
    assert json.loads(target_json)['branches'] == [[2, 4]]
    assert result[0]['content'] != result[1]['content']


@pytest.mark.parametrize('change', ['coverage', 'future_round', 'target', 'scope', 'missing_targets'])
def test_unverifiable_focused_context_is_rejected(change):
    saved = state()
    context = saved['contexts'][1]
    if change == 'coverage':
        context['coverage_snapshot']['covered'] = context['requested_targets']
    elif change == 'future_round':
        context['generation_round'] = 3
    elif change == 'target':
        context['requested_targets'][0]['end'] = 999
    elif change == 'scope':
        context['active_target']['start_line'] = 3
    else:
        del context['requested_targets']
    with pytest.raises(ValueError):
        reconstruct(saved)


def test_duplicate_context_chronology_includes_no_gain_rotations():
    from pathlib import Path

    from adaptive_testgen.evaluation.context_audit import _duplicate_context_index

    saved = {'run_id': 'r', 'config': {'history': 'reset', 'criterion_policy': 'branch_focus'},
             'started_at': 100.0,
             'contexts': [{'generation_round': r} for r in [0, 1, 3]],
             'candidates': [{'round': i, 'accepted': i == 0,
                             'budget_after': {'calls': i + 1}, 'elapsed': 2.0*(i+1)} for i in range(3)]}
    own = [(Path(str(i)), {'request_id': str(i)}) for i in range(4)]
    accounts = {str(i): {'run_id': 'r', 'started_at': 101.0 + 2*i} for i in range(4)}
    assert _duplicate_context_index(saved, own, accounts, 0, [0, 2]) == 0
    assert _duplicate_context_index(saved, own, accounts, 2, [0, 2]) is None
    assert _duplicate_context_index(saved, own, accounts, 3, [0, 2]) == 2
    saved['contexts'][2]['generation_round'] = 4
    assert _duplicate_context_index(saved, own, accounts, 3, [0, 2]) is None
