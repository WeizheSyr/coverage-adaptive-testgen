"""Explicit migration invariants without model calls."""
from dataclasses import asdict
from hashlib import sha256

import pytest

from adaptive_testgen.evaluation import remeasure
from adaptive_testgen.generation.engine import RunConfig, project_hashes
from adaptive_testgen.runtime.storage import atomic_json
from adaptive_testgen.schema import Coverage, ExecutionResult, Target, stable_hash


def fixture_run(tmp_path, monkeypatch):
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'sut.py').write_text('VALUE: int = 1\ndef f():\n    return VALUE\n')
    config = asdict(RunConfig(str(project), 'sut.py'))
    run_id = stable_hash(config)[:24]
    old, added = Target('sut.py', 3), Target('sut.py', 1)
    initial = Coverage({old})
    final = Coverage({old}, {old})
    execution = ExecutionResult('passed', final).to_dict()
    candidate = {'round': 0, 'session': 0, 'accepted': True, 'outcome': 'passed',
                 'filename': 'test_f.py', 'code': 'def test_f(): pass\n',
                 'execution': execution, 'coverage_after': final.to_dict()}
    fingerprints = {'config': stable_hash(config), 'project': project_hashes(project),
                    'environment': 'env', 'generator': {'old': True}}
    original = {'schema_version': 1, 'run_id': run_id, 'config': config, 'fingerprints': fingerprints,
                'initial_coverage': initial.to_dict(), 'coverage': final.to_dict(), 'valid': True,
                'candidates': [candidate], 'accepted_count': 1, 'contexts': [],
                'final_execution': execution, 'stop_reason': 'round_limit', 'wall_seconds': 7}
    state = {'run_id': run_id, 'config': config, 'fingerprints': fingerprints,
             'initial_coverage': initial.to_dict(), 'candidates': [candidate],
             'suite': {'test_f.py': candidate['code']}, 'result': original}
    directory = tmp_path / 'original'
    atomic_json(directory / 'checkpoint.json', {'schema_version': 1, 'sha256': stable_hash(state), 'state': state})
    atomic_json(directory / 'result.json', original)
    monkeypatch.setattr(remeasure, 'environment_fingerprint', lambda _: 'env')
    monkeypatch.setattr(remeasure, 'code_provenance', lambda: {'new': True})
    calls = []
    class MockRunner:
        def __init__(self, *args, **kwargs):
            pass
        def stable_suite(self, suite, targets, repeats):
            calls.append(dict(suite))
            coverage = Coverage({old, added}, {old, added} if suite else set())
            return ExecutionResult('passed' if suite else 'no_tests', coverage,
                                   details={'measurement_schema': 'canonical-source-v2'})
    monkeypatch.setattr(remeasure, 'Runner', MockRunner)
    return directory / 'checkpoint.json', original, calls, old, added


def test_explicit_migration_preserves_history_and_checks_accepted_prefixes(tmp_path, monkeypatch):
    checkpoint, original, calls, _, added = fixture_run(tmp_path, monkeypatch)
    before = {p.name: sha256(p.read_bytes()).hexdigest() for p in checkpoint.parent.iterdir()}
    result = remeasure.remeasure_completed(checkpoint, tmp_path / 'derived')
    assert before == {p.name: sha256(p.read_bytes()).hexdigest() for p in checkpoint.parent.iterdir()}
    assert len(calls) == 3  # initial, accepted prefix, independent final replay
    assert result['candidates'] == original['candidates']
    assert result['fingerprints'] == original['fingerprints']
    assert result['wall_seconds'] == 7 and result['stop_reason'] == 'round_limit'
    assert not result['candidate_trajectory_compatible']
    assert result['evaluation_provenance']['universe_added_since_initial'] == [added.to_dict()]
    assert result['replayed_accepted_trajectory'][0]['admission_verified']
    assert result['original_generation_measurement']['coverage'] == original['coverage']
    with pytest.raises(FileExistsError):
        remeasure.remeasure_completed(checkpoint, tmp_path / 'derived')


@pytest.mark.parametrize('failure', ['initial_changed', 'universe_removed', 'admission_lost', 'old_runner'])
def test_invalid_migrations_are_rejected(tmp_path, monkeypatch, failure):
    checkpoint, _, _, old, added = fixture_run(tmp_path, monkeypatch)
    class BadRunner:
        def __init__(self, *args, **kwargs):
            pass
        def stable_suite(self, suite, targets, repeats):
            universe = {added} if failure == 'universe_removed' else {old, added}
            covered = ({old} if failure == 'initial_changed' else set()) if not suite else (
                set() if failure == 'admission_lost' else universe)
            return ExecutionResult('passed' if suite else 'no_tests', Coverage(universe, covered),
                                   details={} if failure == 'old_runner' else {'measurement_schema': 'canonical-source-v2'})
    monkeypatch.setattr(remeasure, 'Runner', BadRunner)
    with pytest.raises(ValueError):
        remeasure.remeasure_completed(checkpoint, tmp_path / 'derived')
    assert not (tmp_path / 'derived').exists()


def test_tampered_completed_result_is_rejected(tmp_path, monkeypatch):
    checkpoint, original, _, _, _ = fixture_run(tmp_path, monkeypatch)
    original['stop_reason'] = 'changed'
    atomic_json(checkpoint.parent / 'result.json', original)
    with pytest.raises(ValueError, match='disagrees'):
        remeasure.remeasure_completed(checkpoint, tmp_path / 'derived')


def test_derived_result_is_compatible_with_pure_report(tmp_path, monkeypatch):
    from adaptive_testgen.evaluation.report import build_report
    checkpoint, _, _, _, _ = fixture_run(tmp_path, monkeypatch)
    result = remeasure.remeasure_completed(checkpoint, tmp_path / 'derived')
    report = build_report([tmp_path / 'derived' / result['run_id'] / 'result.json'])
    assert report['runs'][0]['line']['rate'] == 1.0


def test_real_future_annotation_canonical_migration(tmp_path, monkeypatch):
    import json
    import os

    from adaptive_testgen.execution import Runner as RealRunner
    if os.environ.get('RUN_CANONICAL_INTEGRATION') != '1':
        pytest.skip('Requires host Bubblewrap namespaces and canonical-source-v2 Runner')
    checkpoint, _, _, _, _ = fixture_run(tmp_path, monkeypatch)
    state = json.loads(checkpoint.read_text())['state']
    root = tmp_path / 'project'
    # Bare annotation generates different line events if future annotations leaks
    # into coverage's compile. The canonical worker must compile original flags.
    (root / 'sut.py').write_text('class C:\n    value: int\ndef f():\n    return 7\n')
    code = 'from sut import f\ndef test_f():\n    assert f() == 7\n'
    suite = {'test_f.py': code}
    runner = RealRunner(root, state['config']['python'], backend='bubblewrap')
    initial = runner.stable_suite({}, ['sut.py'], 2)
    final = runner.stable_suite(suite, ['sut.py'], 2)
    assert initial.details['measurement_schema'] == 'canonical-source-v2'
    assert initial.coverage.universe == final.coverage.universe
    assert final.outcome == 'passed'
    removed = Target('sut.py', 2)
    assert removed in initial.coverage.universe
    historical_initial = Coverage(initial.coverage.universe - {removed}, initial.coverage.covered)
    state['fingerprints']['project'] = project_hashes(root)
    state['initial_coverage'] = historical_initial.to_dict()
    state['suite'] = suite
    state['candidates'][0].update(code=code, execution=final.to_dict(), coverage_after=final.coverage.to_dict())
    state['result'].update(fingerprints=state['fingerprints'], candidates=state['candidates'],
                           initial_coverage=historical_initial.to_dict(), coverage=final.coverage.to_dict(),
                           final_execution=final.to_dict())
    atomic_json(checkpoint, {'schema_version': 1, 'sha256': stable_hash(state), 'state': state})
    atomic_json(checkpoint.parent / 'result.json', state['result'])
    monkeypatch.setattr(remeasure, 'Runner', RealRunner)
    result = remeasure.remeasure_completed(checkpoint, tmp_path / 'real-derived')
    assert result['evaluation_provenance']['universe_added_since_initial'] == [removed.to_dict()]
    assert result['coverage'] == final.coverage.to_dict()
