import json
from pathlib import Path

import pytest

from adaptive_testgen.evaluation.context_audit import (
    audit_sent_contexts,
    dependency_literals,
    dependency_text,
    reconstruct,
    write_audit,
)


def test_dependency_encoding_preserves_historical_bytes_and_values():
    dependencies = {'mode': 'prefetch', 'records': [{'symbol': 'f', 'source': 'unused',
                     'returns': ['"a, b: c"']}], 'missing': []}
    context = {'dependencies': dependencies}
    historical = dependency_text(context)
    assert historical == json.dumps({'summary_kind': 'extractive_ast', 'mode': 'prefetch',
                                     'records': [{'symbol': 'f', 'returns': ['"a, b: c"']}],
                                     'missing': []}, sort_keys=True)
    dependencies['encoding'] = 'compact_json_v1'
    compact = dependency_text(context)
    assert json.loads(compact) == json.loads(historical)
    assert len(compact) < len(historical)
    assert 'a, b: c' in compact
    dependencies['encoding'] = 'unknown_future_encoding'
    with pytest.raises(ValueError, match='Unknown dependency prompt encoding'):
        dependency_text(context)


def fixture(tmp_path: Path):
    root = tmp_path / 'runs'
    run = root / 'r'
    run.mkdir(parents=True)
    coverage = {'universe': [{'path': 'm.py', 'line': 1, 'end': None}], 'covered': []}
    context = {'view': {'text': 'def f(): return 1', 'strategy': 'full', 'source_hash': 'hash',
                        'retained_lines': [1], 'fallback_reason': None, 'metadata': {'support_context': 'import math'}},
               'dependencies': {'mode': 'prefetch', 'records': [], 'missing': []},
               'active_target': {'qualname': 'f'}}
    state = {'run_id': 'r', 'config': {'target_file': 'm.py', 'qualname': 'f', 'strategy': 'full', 'history': 'reset', 'dependencies': 'prefetch'},
             'initial_coverage': coverage, 'contexts': [context], 'candidates': [], 'messages': []}
    prompt = reconstruct(state)[0]['content']
    messages = [{'role': 'system', 'content': 'instruction'}, {'role': 'user', 'content': prompt}]
    state['messages'] = messages
    (run / 'checkpoint.json').write_text(json.dumps({'state': state}))
    audits = tmp_path / 'audits'
    audits.mkdir()
    (audits / 'request.json').write_text(json.dumps({'run_id': 'r', 'request_id': 'q', 'status': 'completed', 'request': {'input': messages}, 'usage': {'input_tokens': 50}}))
    ledger = tmp_path / 'ledger.json'
    ledger.write_text(json.dumps({'requests': {'q': {'run_id': 'r', 'status': 'completed', 'started_at': 1}}}))
    return root, audits, ledger, state


def test_exact_sent_components_and_immutable_output(tmp_path):
    root, audits, ledger, state = fixture(tmp_path)
    report = audit_sent_contexts([root], audits, ledger)
    row = report['requests'][0]
    assert row['match_status'] == 'exact_unique'
    assert row['actual_api_input_tokens'] == 50
    assert row['checkpoint_messages_equal']
    assert row['exact_full_view_references'] == [{'run_id': 'r', 'context_index': 0}]
    assert sum(part['bytes'] for part in row['components'].values()) == sum(len(m['content'].encode()) for m in state['messages'])
    write_audit(report, tmp_path / 'out')
    assert (tmp_path / 'out/requests.csv').exists()


def test_similar_payload_is_not_exact_and_missing_audit_is_unknown(tmp_path):
    root, audits, ledger, state = fixture(tmp_path)
    path = audits / 'request.json'
    data = json.loads(path.read_text())
    data['request']['input'][1]['content'] += ' '
    path.write_text(json.dumps(data))
    report = audit_sent_contexts([root], audits, ledger)
    assert report['requests'][0]['match_status'] == 'unmatched'
    assert report['contexts'][0]['status'] == 'unknown_unmatched_request'
    path.unlink()
    report = audit_sent_contexts([root], audits, ledger)
    assert report['contexts'][0]['status'] == 'unknown_missing_request_audit'


def test_identical_contexts_preserve_ambiguity(tmp_path):
    root, audits, ledger, state = fixture(tmp_path)
    state['contexts'].append(state['contexts'][0])
    state['candidates'].append({'accepted': True, 'round': 0, 'coverage_after': state['initial_coverage']})
    (root / 'r/checkpoint.json').write_text(json.dumps({'state': state}))
    report = audit_sent_contexts([root], audits, ledger)
    assert report['requests'][0]['match_status'] == 'ambiguous'
    assert all(row['status'] == 'ambiguous_sent' for row in report['contexts'])


def test_module_target_reconstruction_and_docstring_literal_evidence(tmp_path):
    _, _, _, state = fixture(tmp_path)
    state['config']['qualname'] = None
    state['contexts'][0]['active_target'] = {'qualname': None}
    assert 'Target: <module>' in reconstruct(state)[0]['content']
    doc = 'x' * 300
    context = {'dependencies': {'records': [{'source': f'def f():\n    """{doc}"""\n    return 1', 'symbol': 'f', 'constants': [repr(doc)]}]}}
    assert dependency_literals(context)[0]['is_exact_source_docstring']
