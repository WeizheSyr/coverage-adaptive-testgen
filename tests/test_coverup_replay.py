"""Native suite replay invariants, without generation or API access."""
import json
from hashlib import sha256

import pytest

from adaptive_testgen.evaluation import coverup_replay as replay
from adaptive_testgen.runtime.storage import atomic_json
from adaptive_testgen.schema import Coverage, ExecutionResult, Target, stable_hash


def fixture_native(tmp_path, monkeypatch):
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'sut.py').write_text('def f():\n    return 1\n')
    directory = tmp_path / 'native'
    directory.mkdir()
    receipt = tmp_path / 'receipt.json'
    atomic_json(receipt, {'commit': 'upstream'})
    (directory / 'tests').mkdir()
    (directory / 'tests/test_first.py').write_text('from sut import f\ndef test_f(): assert f() == 1\n')
    config = {'project_root': str(project), 'python': '/native/python', 'source_receipt': str(receipt),
              'module_files': ['sut.py'], 'max_calls': 12, 'max_usd': 0.2, 'repeat': 0}
    source = {'sut.py': sha256((project / 'sut.py').read_bytes()).hexdigest()}
    native = {'track': replay.TRACK, 'config': config, 'source_hashes': source,
              'upstream_commit': 'upstream', 'upstream_receipt_sha256': sha256(receipt.read_bytes()).hexdigest(),
              'generated_tests': ['tests/test_first.py'], 'environment': {'native-package': '1'},
              'stop_reason': 'worker_stopped', 'completed': False, 'wall_seconds': 3}
    native['run_id'] = 'coverup-' + stable_hash({'config': config, 'source': source, 'upstream': 'upstream'})[:24]
    artifact = directory / 'adaptation-result.json'
    atomic_json(artifact, native)
    monkeypatch.setattr(replay, 'environment_fingerprint', lambda _: 'common-env')
    monkeypatch.setattr(replay, 'code_provenance', lambda: {'evaluation': 'new'})
    calls = []
    target = Target('sut.py', 2)

    class Runner:
        def __init__(self, root, python, timeout, *, backend):
            assert root == project and python == '/common/python' and backend == 'bubblewrap'
        def stable_suite(self, suite, targets, repeats):
            assert targets == ['sut.py'] and repeats >= 2
            calls.append(dict(suite))
            return ExecutionResult('passed' if suite else 'no_tests', Coverage({target}, {target} if suite else set()),
                                   details={'measurement_schema': 'canonical-source-v2'})

    monkeypatch.setattr(replay, 'Runner', Runner)
    return artifact, native, calls


def run(artifact, tmp_path, **kwargs):
    return replay.replay_coverup(artifact, tmp_path / 'derived', python='/common/python',
                                 expected_environment='common-env', **kwargs)


def test_native_partial_run_preserved_without_inventing_candidates(tmp_path, monkeypatch):
    artifact, native, calls = fixture_native(tmp_path, monkeypatch)
    before = replay._inventory(artifact.parent)
    result = run(artifact, tmp_path)
    assert replay._inventory(artifact.parent) == before
    assert result['native_generation'] == native and result['run_id'] == native['run_id']
    assert result['valid'] and len(calls) == 2
    assert result['accepted_count'] is None and result['candidates'] == []
    assert result['native_accepted_test_files'] == ['test_first.py']
    assert result['config']['max_calls'] == 12 and result['config']['max_usd'] == 0.2
    assert result['fingerprints']['generator']['native_environment'] == native['environment']
    assert result['evaluation_provenance']['environment'] == 'common-env'
    assert not result['engine_checkpoint_compatible'] and not result['wall_time_comparable']
    with pytest.raises(FileExistsError):
        run(artifact, tmp_path)


@pytest.mark.parametrize('corrupt', ['source', 'identity', 'receipt', 'unlisted', 'unsafe'])
def test_tampered_inputs_fail_before_runner(tmp_path, monkeypatch, corrupt):
    artifact, native, calls = fixture_native(tmp_path, monkeypatch)
    if corrupt == 'source':
        (tmp_path / 'project/sut.py').write_text('changed')
    elif corrupt == 'receipt':
        (tmp_path / 'receipt.json').write_text('{}')
    elif corrupt == 'unlisted':
        (artifact.parent / 'tests/test_extra.py').write_text('')
    elif corrupt == 'unsafe':
        native['generated_tests'] = ['../outside.py']
        atomic_json(artifact, native)
    else:
        native['run_id'] = 'wrong'
        atomic_json(artifact, native)
    with pytest.raises((ValueError, KeyError)):
        run(artifact, tmp_path)
    assert calls == [] and not (tmp_path / 'derived').exists()


def test_attested_prefixes_replayed_without_admission_claim(tmp_path, monkeypatch):
    artifact, _, calls = fixture_native(tmp_path, monkeypatch)
    suite = replay.inspect_native(artifact)['suite']
    manifest = tmp_path / 'prefix.json'
    atomic_json(manifest, {'kind': 'attested_native_acceptance_order', 'order_evidence': 'native write receipt',
                          'native_artifact_sha256': sha256(artifact.read_bytes()).hexdigest(),
                          'files': list(suite), 'test_sha256': {k: sha256(v.encode()).hexdigest() for k, v in suite.items()}})
    result = run(artifact, tmp_path, prefix_manifest=manifest)
    assert len(calls) == 3
    assert not result['replayed_native_prefixes'][0]['native_admission_revalidated']
    assert result['evaluation_provenance']['prefix_manifest']['sha256'] == sha256(manifest.read_bytes()).hexdigest()


@pytest.mark.parametrize('kind', ['old_schema', 'denominator', 'invalid_final', 'environment'])
def test_canonical_failures_are_not_successes(tmp_path, monkeypatch, kind):
    artifact, _, _ = fixture_native(tmp_path, monkeypatch)
    original = replay.Runner
    class Broken(original):
        def stable_suite(self, suite, targets, repeats):
            result = super().stable_suite(suite, targets, repeats)
            if kind == 'old_schema':
                result.details = {}
            elif kind == 'denominator' and suite:
                result.coverage.universe.add(Target('sut.py', 1))
            elif kind == 'invalid_final' and suite:
                result.outcome = 'assertion'
            return result
    monkeypatch.setattr(replay, 'Runner', Broken)
    if kind == 'environment':
        monkeypatch.setattr(replay, 'environment_fingerprint', lambda _: 'wrong')
    if kind == 'invalid_final':
        result = run(artifact, tmp_path)
        assert not result['valid'] and not result['coverage']['covered']
    else:
        with pytest.raises(ValueError):
            run(artifact, tmp_path)
        assert not (tmp_path / 'derived').exists()


def test_prefix_manifest_does_not_invent_order_from_filename(tmp_path, monkeypatch):
    artifact, _, _ = fixture_native(tmp_path, monkeypatch)
    manifest = tmp_path / 'prefix.json'
    manifest.write_text(json.dumps({'files': ['test_first.py']}))
    with pytest.raises(ValueError, match='explicit native acceptance evidence'):
        run(artifact, tmp_path, prefix_manifest=manifest)


def test_report_preserves_native_na_and_ledger_lookup_identity(tmp_path, monkeypatch):
    from adaptive_testgen.evaluation.report import build_report
    artifact, native, _ = fixture_native(tmp_path, monkeypatch)
    result = run(artifact, tmp_path)
    report = build_report([tmp_path / 'derived' / result['run_id'] / 'result.json'],
                          expected_run_ids=[native['run_id']])
    row = report['runs'][0]
    assert row['run_id'] == native['run_id'] and row['valid']
    assert row['accepted_count'] is None and row['validity']['candidate_count'] is None
    assert row['native_accepted_test_file_count'] == 1
    assert row['cost']['actual_usd'] is None  # never borrow checkpoint's native cost


def test_original_artifact_mutation_during_replay_rejected(tmp_path, monkeypatch):
    artifact, _, _ = fixture_native(tmp_path, monkeypatch)
    original = replay.Runner
    class Mutator(original):
        def stable_suite(self, suite, targets, repeats):
            execution = super().stable_suite(suite, targets, repeats)
            if suite:
                (artifact.parent / 'new_unexpected_file').write_text('changed')
            return execution
    monkeypatch.setattr(replay, 'Runner', Mutator)
    with pytest.raises(ValueError, match='changed'):
        run(artifact, tmp_path)
    assert not (tmp_path / 'derived').exists()
