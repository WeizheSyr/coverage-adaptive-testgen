"""Offline seal publication gates; validators are fake and no clients are constructed."""
import importlib.util
import json
from dataclasses import asdict
from pathlib import Path

import pytest

from adaptive_testgen.generation.engine import RunConfig
from adaptive_testgen.schema import stable_hash


def write(path, data):
    path.write_text(json.dumps(data))
    return path


@pytest.fixture
def fixture(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location('seal_formal', Path(__file__).parents[1] / 'scripts/seal-formal-protocol.py')
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    runtime = {'commit': 'formal-runtime', 'dirty': False, 'source_files': {'method': 'identical'}}
    monkeypatch.setattr(script, 'code_provenance', lambda: runtime)
    receipt = write(tmp_path / 'runtime.json', runtime)
    upstream = write(tmp_path / 'upstream.json', {'commit': 'upstream'})
    ledger = write(tmp_path / 'ledger.json', {'limits': {'usd': 200}, 'prices': {'model': 'gpt-6-luna'}})
    campaign = write(tmp_path / 'campaign.json', {'ledger': str(ledger)})
    rows = []
    for n in range(480):
        native = n >= 456
        rows.append({'run_id': str(n), 'runner_kind': 'native_coverup' if native else 'engine',
                     'treatment': 'core-full' if n < 288 else 'auxiliary',
                     'config': {'project_root': str(tmp_path / 'sut'), 'source_receipt': str(upstream)}})
    candidate = write(tmp_path / 'candidate.json', {'runs': rows, 'expected_run_count': 480,
                       'campaign': str(campaign), 'dry_run_only': True, 'method_lock_required': True,
                       'protocol_finalization_required': True})
    underlying = write(tmp_path / 'underlying.json', {'passed': True})
    attest = write(tmp_path / 'attestation.json', {'passed': True,
                        'evidence_files': {str(underlying): script.digest(underlying)}})
    preflight = write(tmp_path / 'preflight.json', {'passed': True, 'identities_unchanged': True,
                        'manifest_sha256': script.digest(candidate), 'runtime': runtime,
                        'projects': {}, 'environments': {},
                        'rows': [{**script.reference(underlying), 'passed': True}],
                        'preflights': {r['run_id']: script.reference(attest) for r in rows}})
    heldout_configs = [asdict(RunConfig(project_root='/heldout', target_file='sut.py', repeat=i)) for i in range(60)]
    expected = write(tmp_path / 'heldout-expected.json', {'runs': heldout_configs})
    completed = write(tmp_path / 'completed.json', [{'task_id': stable_hash(c)[:24], 'status': 'completed'} for c in heldout_configs])
    gate = write(tmp_path / 'gate.json', {'summary': {'input_gate_decision': 'robust_fail'}})
    analysis = write(tmp_path / 'analysis.json', {'note': 'Unfavorable decision evidence deliberately allowed'})
    decision = write(tmp_path / 'decision.json', {'method_locked': True, 'heldout_completed': 60, 'heldout_expected': 60,
                       'rationale': 'Preserve chosen method despite unfavorable example; outcomes do not gate sealing',
                       'original_method_commit': script.METHOD_COMMIT, 'runtime_commit': runtime['commit'],
                       'heldout_expected_path': str(expected), 'heldout_completion_path': str(completed),
                       'heldout_gate_path': str(gate), 'heldout_analysis_path': str(analysis),
                       'evidence_files': {str(p): script.digest(p) for p in (expected, completed, gate, analysis)},
                       'method_equivalence': {'attested': True, 'rationale': 'Root audited exact method files',
                            'original_method_commit': script.METHOD_COMMIT, 'runtime_commit': runtime['commit'],
                            'evidence_files': {str(receipt): script.digest(receipt)}}})
    calls = []
    def validate(launch, canonical):
        assert canonical == campaign
        assert all(launch[x] is False for x in ('dry_run_only', 'method_lock_required', 'protocol_finalization_required'))
        assert not (tmp_path / 'sealed/launch.json').exists()
        freeze = script.read(Path(launch['freeze_receipt']['path']))
        assert freeze['matrix_sha256'] == stable_hash(rows)
        assert freeze['runtime'] == runtime
        calls.append(launch)
        return {'expected_count': 480}
    monkeypatch.setattr(script, 'validate', validate)
    args = (candidate, preflight, receipt, campaign, decision, [gate], [analysis], tmp_path / 'sealed')
    return script, args, calls


def test_seal_publishes_only_after_validation_preserves_drafts_and_accepts_unfavorable_evidence(fixture):
    script, args, calls = fixture
    original = args[0].read_bytes()
    ledger = Path(script.read(args[3])['ledger'])
    before_ledger = ledger.read_bytes()
    launch = script.seal(*args)
    assert len(calls) == 1 and not launch['dry_run_only']
    assert args[0].read_bytes() == original and ledger.read_bytes() == before_ledger
    assert len(script.read(args[-1] / 'core.json')['runs']) == 288
    assert len(script.read(args[-1] / 'engine.json')['runs']) == 456
    assert len(script.read(args[-1] / 'native.json')['runs']) == 24
    for name in ('core', 'engine', 'native'):
        assert script.read(args[-1] / (name + '.json'))['dry_run_only'] is True
    freeze = script.read(args[-1] / 'freeze-receipt.json')
    snapshot = Path(freeze['ledger_snapshot_at_seal']['path'])
    assert snapshot.parent == args[-1] and snapshot.read_bytes() == before_ledger
    assert freeze['ledger_snapshot_at_seal']['sha256'] == script.digest(snapshot)
    assert str(ledger) not in freeze['evidence_files']
    assert not (args[-1] / 'failure.json').exists()
    with pytest.raises(FileExistsError):
        script.seal(*args)


@pytest.mark.parametrize('failure', ['incomplete', 'bad_hash', 'method_mismatch', 'runtime', 'preflight', 'actual_incomplete'])
def test_incomplete_or_changed_proofs_never_publish(fixture, monkeypatch, failure):
    script, args, calls = fixture
    decision = script.read(args[4])
    if failure == 'incomplete':
        decision['heldout_completed'] = 21
    elif failure == 'bad_hash':
        decision['evidence_files'][decision['heldout_gate_path']] = 'wrong'
    elif failure == 'method_mismatch':
        decision['method_equivalence']['runtime_commit'] = 'different'
    elif failure == 'runtime':
        monkeypatch.setattr(script, 'code_provenance', lambda: {'dirty': True})
    elif failure == 'preflight':
        preflight = script.read(args[1])
        preflight['passed'] = False
        write(args[1], preflight)
    else:
        path = Path(decision['heldout_completion_path'])
        write(path, script.read(path)[:21])
        decision['evidence_files'][str(path)] = script.digest(path)
    write(args[4], decision)
    with pytest.raises(ValueError):
        script.seal(*args)
    assert not calls and not (args[-1] / 'launch.json').exists()
    assert script.read(args[-1] / 'failure.json')['status'] == 'failed_not_launchable'


def test_validator_failure_preserves_attempt_and_external_receipt_without_launch(fixture, monkeypatch):
    script, args, _ = fixture
    def reject(*_):
        raise ValueError('Insufficient campaign headroom')
    monkeypatch.setattr(script, 'validate', reject)
    with pytest.raises(ValueError, match='headroom'):
        script.seal(*args)
    assert (args[-1] / 'attempt.json').exists() and (args[-1] / 'freeze-receipt.json').exists()
    assert not (args[-1] / 'launch.json').exists()


def test_evidence_change_during_validation_blocks_publication(fixture, monkeypatch):
    script, args, _ = fixture
    def mutate(*_):
        args[5][0].write_text('{}')
        return {}
    monkeypatch.setattr(script, 'validate', mutate)
    with pytest.raises(ValueError, match='hash mismatch'):
        script.seal(*args)
    assert not (args[-1] / 'launch.json').exists()
