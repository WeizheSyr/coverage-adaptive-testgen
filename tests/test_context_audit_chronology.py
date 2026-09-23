import copy
import json

import pytest

from adaptive_testgen.evaluation.context_audit import audit_sent_contexts, reconstruct


def make_run(tmp_path):
    root = tmp_path / 'runs'
    run = root / 'r'
    run.mkdir(parents=True)
    audits = tmp_path / 'audits'
    audits.mkdir()
    coverage = {'universe': [{'path': 'm.py', 'line': 2, 'end': None}], 'covered': []}
    view = {'text': 'def f():\n    return 1', 'strategy': 'adaptive', 'source_hash': 'source',
            'retained_lines': [1, 2], 'fallback_reason': None, 'metadata': {'support_context': ''}}
    context = {'view': view, 'dependencies': {'mode': 'prefetch', 'records': [], 'missing': []},
               'active_target': {'qualname': 'f'}}
    state = {'run_id': 'r', 'started_at': 100.0,
             'config': {'target_file': 'm.py', 'qualname': 'f', 'strategy': 'adaptive', 'history': 'reset', 'dependencies': 'prefetch'},
             'initial_coverage': coverage, 'contexts': [context, copy.deepcopy(context)],
             'candidates': [{'accepted': True, 'round': 0, 'coverage_after': coverage,
                             'elapsed': 2.0, 'budget_after': {'calls': 1}}], 'messages': []}
    ledger = {'requests': {f'q{i}': {'run_id': 'r', 'status': 'completed', 'started_at': when}
                           for i, when in enumerate([101.0, 103.0])}}
    return root, audits, tmp_path / 'ledger.json', state, ledger


def execute(fixture):
    root, audits, ledger_path, state, ledger = fixture
    prompt = reconstruct(state)[0]['content']
    messages = [{'role': 'user', 'content': prompt}]
    state['messages'] = messages
    (root / 'r/checkpoint.json').write_text(json.dumps({'state': state}))
    ledger_path.write_text(json.dumps(ledger))
    for i in range(2):
        (audits / f'q{i}.json').write_text(json.dumps({'run_id': 'r', 'request_id': f'q{i}',
            'status': 'completed', 'request': {'input': messages}}))
    return audit_sent_contexts([root], audits, ledger_path)


def test_duplicate_prompt_uses_event_boundary_and_decomposes_exact_bytes(tmp_path):
    fixture = make_run(tmp_path)
    report = execute(fixture)
    assert [r['match_status'] for r in report['requests']] == ['exact_unique'] * 2
    assert all(r['match_resolution'] == 'accepted_event_chronology' for r in report['requests'])
    assert [r['active_context_index'] for r in report['requests']] == [0, 1]
    assert [r['context_indices_in_history'] for r in report['requests']] == [[[0]], [[1]]]
    assert all(c['status'] == 'sent_exact' and c['exact_occurrences'] == 1 for c in report['contexts'])
    size = len(reconstruct(fixture[3])[0]['content'].encode())
    for row in report['requests']:
        assert row['components']['unknown']['bytes'] == 0
        assert row['components']['source']['bytes'] > 0
        assert sum(x['bytes'] for x in row['components'].values()) == size


@pytest.mark.parametrize('fault', ['missing_budget', 'missing_start', 'timestamp_tie',
                                  'boundary_tie', 'wrong_calls', 'missing_audit',
                                  'retained_history', 'nan_time', 'outside_boundary'])
def test_missing_or_conflicting_chronology_stays_ambiguous(tmp_path, fault):
    fixture = make_run(tmp_path)
    state, ledger = fixture[3:]
    if fault == 'missing_budget':
        state['candidates'][0].pop('budget_after')
    elif fault == 'missing_start':
        state.pop('started_at')
    elif fault == 'timestamp_tie':
        ledger['requests']['q1']['started_at'] = 101.0
    elif fault == 'boundary_tie':
        ledger['requests']['q1']['started_at'] = 102.0
    elif fault == 'wrong_calls':
        state['candidates'][0]['budget_after']['calls'] = 2
    elif fault == 'missing_audit':
        ledger['requests']['q2'] = {'run_id': 'r', 'started_at': 104, 'status': 'unknown'}
    elif fault == 'retained_history':
        state['config']['history'] = 'retain'
    elif fault == 'nan_time':
        ledger['requests']['q1']['started_at'] = float('nan')
    else:
        ledger['requests']['q0']['started_at'] = 102.5
    report = execute(fixture)
    assert all(r['match_status'] == 'ambiguous' for r in report['requests'])
    assert all(c['status'] == 'ambiguous_sent' for c in report['contexts'])


def test_anchored_postgain_context_reconstructs_exact_original_anchor_payload(tmp_path):
    fixture = make_run(tmp_path)
    state = fixture[3]
    context = state['contexts'][1]
    context['target_encoding'] = 'compact_v3_anchors'
    context['target_anchors'] = {'2': '    return 1'}
    from adaptive_testgen.context.targets import render_targets
    from adaptive_testgen.schema import Coverage
    missing = Coverage.from_dict(state['initial_coverage']).missing
    rendered = render_targets(missing, 'm.py', anchors=context['target_anchors'])
    prompt = reconstruct(state)[1]['content']
    assert f'Remaining original targets: {rendered}\nModule/class support:' in prompt
    assert 'return 1' in rendered
    assert reconstruct(state)[0]['content'] != prompt


def test_cached_response_reuse_does_not_require_an_extra_request(tmp_path):
    fixture = make_run(tmp_path)
    state = fixture[3]
    state['candidates'].append({'accepted': False, 'round': 1,
        'coverage_after': state['initial_coverage'], 'elapsed': 2.5, 'budget_after': {'calls': 1}})
    report = execute(fixture)
    assert [r['active_context_index'] for r in report['requests']] == [0, 1]
    assert all(r['match_resolution'] == 'accepted_event_chronology' for r in report['requests'])


def test_resolved_earlier_prompt_does_not_mark_later_cached_only_rotation_sent(tmp_path):
    fixture = make_run(tmp_path)
    state, ledger = fixture[3:]
    state['config']['criterion_policy'] = 'branch_focus'
    coverage = state['initial_coverage']
    for index, context in enumerate(state['contexts']):
        context.update(requested_targets=coverage['universe'], coverage_snapshot=coverage,
                       generation_round=0 if index == 0 else 2,
                       reason='initial' if index == 0 else 'criterion_rotation')
    state['candidates'] = [
        {'accepted': False, 'round': 0, 'coverage_after': coverage,
         'elapsed': 2.0, 'budget_after': {'calls': 1}},
        {'accepted': False, 'round': 1, 'coverage_after': coverage,
         'elapsed': 4.0, 'budget_after': {'calls': 2}},
        {'accepted': False, 'round': 2, 'coverage_after': coverage,
         'elapsed': 5.0, 'budget_after': {'calls': 2}},
    ]
    report = execute(fixture)
    assert [r['active_context_index'] for r in report['requests']] == [0, 0]
    assert all(r['match_resolution'] == 'context_event_chronology' for r in report['requests'])
    assert [r['status'] for r in report['contexts']] == ['sent_exact', 'constructed_not_sent']
    assert [r['exact_occurrences'] for r in report['contexts']] == [2, 0]
    # If one request ties a creation boundary, evidence is genuinely unresolved.
    ledger['requests']['q1']['started_at'] = 104.0
    unresolved = execute(fixture)
    assert all(r['match_status'] == 'ambiguous' for r in unresolved['requests'])
    assert all(c['status'] == 'ambiguous_sent' for c in unresolved['contexts'])
