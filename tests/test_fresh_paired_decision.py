"""Formal readiness cannot be inferred from completion or a reported pass alone."""
import copy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

SPEC = importlib.util.spec_from_file_location(
    'fresh_decision', Path(__file__).parents[1] / 'scripts/verify-fresh-paired-decision.py')
decision = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(decision)


def summaries():
    pairs = [{'module_id': str(m), 'repeat': r, 'adaptive_run_id': f'a{m}-{r}',
              'native_run_id': f'n{m}-{r}'} for m in range(3) for r in range(5)]
    design = {'scope': 'validation', 'mode': 'fresh_paired_validation', 'modules': [0, 1, 2],
              'repeat_ids': list(range(5)), 'pairs': pairs}
    retention = {'contexts': 10, 'requested': 20, 'retained': 20}
    report = {'scope': 'validation', 'reuse_scope': 'fresh_paired_validation', 'pairs': copy.deepcopy(pairs),
              'evidence_status': 'complete', 'adaptive_all_valid': True,
              'decision': 'conservative_directional_pass', 'pending_request_ids': [],
              'bounds': {m: {'difference': [{'fraction': [1, 100]}, {'fraction': [1, 10]}]}
                         for m in ('line', 'branch')},
              'mechanism': {'passed': True, 'macro': {'fraction': [1, 10]}, 'retention': retention}}
    branch = {'decision': 'pass', 'branch_gate': 'pass', 'attribution_gate': 'pass',
              'evidence_hashes_verified': True, 'issues': [], 'planned_runs': 15,
              'fixed_module_denominator': 3, 'threshold': .1, 'macro_fraction': [1, 10],
              'retention': copy.deepcopy(retention)}
    return report, branch, design


def test_summary_requires_both_conditions_and_exact_boundary():
    decision.validate_summary(*summaries())


@pytest.mark.parametrize('kind', ['development', 'missing_pair', 'changed_pair', 'invalid_adaptive',
                                  'pending', 'zero_line', 'negative_branch', 'branch_shortfall',
                                  'retention_loss', 'attribution_failure', 'threshold_change'])
def test_completion_or_self_reported_pass_is_insufficient(kind):
    r, b, d = summaries()
    if kind == 'development':
        d['scope'] = r['scope'] = 'development'
    elif kind == 'missing_pair':
        r['pairs'].pop()
    elif kind == 'changed_pair':
        r['pairs'][0]['native_run_id'] = 'foreign'
    elif kind == 'invalid_adaptive':
        r['adaptive_all_valid'] = False
    elif kind == 'pending':
        r['pending_request_ids'] = ['pending']
    elif kind == 'zero_line':
        r['bounds']['line']['difference'][0]['fraction'] = [0, 1]
    elif kind == 'negative_branch':
        r['bounds']['branch']['difference'][0]['fraction'] = [-1, 100]
    elif kind == 'branch_shortfall':
        b['macro_fraction'] = [999, 10000]
    elif kind == 'retention_loss':
        b['retention']['retained'] -= 1
    elif kind == 'attribution_failure':
        b['attribution_gate'] = 'fail'
    else:
        b['threshold'] = .05
    with pytest.raises(ValueError):
        decision.validate_summary(r, b, d)


def test_reference_hash_changes_are_rejected(tmp_path):
    path = tmp_path / 'proof.json'
    path.write_text('{"passed":true}')
    ref = decision.reference(path)
    path.write_text('{"passed":false}')
    with pytest.raises(ValueError, match='Changed'):
        decision.checked(ref)


def test_missing_completion_does_not_create_output(tmp_path):
    with pytest.raises(FileNotFoundError):
        decision.create(tmp_path / 'missing.json', tmp_path / 'output')
    assert not (tmp_path / 'output').exists()


def test_preloaded_method_must_match_frozen_bytes(tmp_path, monkeypatch):
    source = tmp_path / '__init__.py'
    source.write_text('version = 1\n')
    runtime = {'source_files': {'src/adaptive_testgen/__init__.py': decision.reference(source)['sha256']}}
    monkeypatch.setattr(decision, 'sys', SimpleNamespace(
        modules={'adaptive_testgen': SimpleNamespace(__file__=str(source))}))
    decision.verify_loaded_method(runtime)
    source.write_text('version = 2\n')
    with pytest.raises(ValueError, match='Loaded method'):
        decision.verify_loaded_method(runtime)


def test_equal_self_reported_gates_still_require_raw_recomputation(tmp_path, monkeypatch):
    report, branch, design = summaries()
    runtime = {'commit': 'a' * 40}
    receipt = {'schema_version': 1, 'analysis_completion': 'completion',
               'fresh_runtime': runtime, 'recomputed_branch': 'branch'}
    completion = {'freeze': 'freeze', 'completion': 'terminal', 'comparison': 'report',
                  'branch_gate': 'branch', 'manifest': 'manifest'}
    mixed = {'runtime': runtime, 'runtime_path': '/unused', 'runtime_commit': 'a' * 40}
    objects = {'completion': completion, 'freeze': {'files': {}, 'mixed_manifest': 'mixed'},
               'mixed': mixed, 'terminal': {'exit_code': 0}, 'report': report, 'branch': branch,
               'manifest': {'design': 'design'}, 'design': design}
    original_read = decision.read
    attempt = tmp_path / 'attempt.json'
    attempt.write_text(json.dumps(receipt))
    monkeypatch.setattr(decision, 'checked', lambda ref: objects[ref])
    monkeypatch.setattr(decision.subprocess, 'check_output',
                        lambda args, **kwargs: 'a' * 40 if 'rev-parse' in args else '')
    called = []

    def recompute(m, c, path):
        called.append(True)
        path.write_text(json.dumps(dict(branch, decision='fail')))
    monkeypatch.setattr(decision, 'recompute_branch', recompute)
    monkeypatch.setattr(decision, 'read', original_read)
    with pytest.raises(ValueError, match='Raw branch mechanism'):
        decision.verify_receipt(attempt)
    assert called == [True]
