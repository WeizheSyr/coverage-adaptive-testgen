import copy
import importlib.util
import json
from argparse import Namespace
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('paired_seal', Path(__file__).parents[1]/'scripts/seal-formal-paired.py')
seal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seal)


def save(path, value):
    path.write_text(json.dumps(value))
    return seal.ref(path)


def fixture(tmp_path):
    test_spec = importlib.util.spec_from_file_location('launch_fixture', Path(__file__).with_name('test_formal_paired_launcher.py'))
    test = importlib.util.module_from_spec(test_spec)
    test_spec.loader.exec_module(test)
    manifest, _, expected = test.contract()
    manifest.update(expected=save(tmp_path/'expected.json', expected), runtime_path=str(tmp_path),
                    canonical_ledger=str(tmp_path/'ledger.json'))
    (tmp_path/'ledger.json').write_text('{}')
    inputs = {'schema_version': 1, 'scope': 'formal648_seal_inputs',
              'files': {manifest['expected']['path']: manifest['expected']['sha256']},
              'manifest': save(tmp_path/'manifest.json', manifest),
              'preflight': save(tmp_path/'preflight.json', {'passed': True, 'runtime': manifest['runtime'],
                                                       'expected_sha256': manifest['expected']['sha256']}),
              'validation_decision': save(tmp_path/'decision.json', {'receipt': 'fixture only'}),
              'analysis_bundle': save(tmp_path/'bundle.json', {'runtime': manifest['runtime'], 'files': {}}),
              'analysis_protocol': save(tmp_path/'protocol.json', {'scope': 'fixture only'})}
    receipt = {'status': 'implementation_verified', 'bundle': inputs['analysis_bundle'],
               'runtime': manifest['runtime'], 'exit_code': 0, 'api_calls': 0, 'ledger_writes': 0,
               'formal_outcomes_verified': False,
               'log': save(tmp_path/'log.json', {}), 'junit': save(tmp_path/'junit.json', {})}
    (tmp_path/'pytest.log').write_text('10 passed in 0.10s\n')
    receipt['log'] = seal.ref(tmp_path/'pytest.log')
    return inputs, receipt


def test_provisional_seal_is_explicitly_generation_disabled(tmp_path):
    inputs, receipt = fixture(tmp_path)
    result = seal.build_provisional(inputs, save(tmp_path/'verification.json', receipt))
    assert result['verification_only'] is True
    path = tmp_path/'provisional.json'
    save(path, result)
    with pytest.raises(ValueError, match='Provisional seal permits check-only'):
        seal.launcher.run(Namespace(seal=path, check_only=False), tmp_path/'ledger.json')


@pytest.mark.parametrize('change', ['preflight', 'bundle', 'runtime', 'exit', 'claim', 'ledger', 'inventory'])
def test_seal_rejects_incomplete_or_changed_inputs(tmp_path, change):
    inputs, receipt = fixture(tmp_path)
    if change == 'preflight':
        proof = seal.reference(inputs['preflight'])
        proof['passed'] = False
        inputs['preflight'] = save(tmp_path/'preflight.json', proof)
    elif change == 'bundle':
        receipt['bundle'] = dict(receipt['bundle'], sha256='0'*64)
    elif change == 'runtime':
        receipt['runtime'] = copy.deepcopy(receipt['runtime'])
        receipt['runtime']['commit'] = 'b'*40
    elif change == 'exit':
        receipt['exit_code'] = 1
    elif change == 'claim':
        receipt['formal_outcomes_verified'] = True
    elif change == 'ledger':
        inputs['files'][str(tmp_path/'ledger.json')] = seal.sha(tmp_path/'ledger.json')
    elif change == 'inventory':
        inputs['files'][str(tmp_path/'ledger.json')] = '0'*64
    with pytest.raises(ValueError):
        seal.build_provisional(inputs, save(tmp_path/'verification.json', receipt))


def test_conflicting_reference_rejected(tmp_path):
    value = save(tmp_path/'a.json', {})
    with pytest.raises(ValueError, match='Conflicting'):
        seal.add_ref({value['path']: '0'*64}, value)


def test_launcher_checks_live_source_not_just_matching_snapshots(tmp_path):
    target = tmp_path/'module.py'
    target.write_text('x = 1\n')
    metadata = {'project_root': str(tmp_path), 'target_file': 'module.py', 'source_sha256': seal.sha(target)}
    original = {'module.py': seal.sha(target)}
    expected = {'target_metadata': {'t': metadata}, 'source_inventory': {'t': original}}
    proof = {'projects': {str(tmp_path): original}}
    def reader(root):
        return {'module.py': seal.sha(root/'module.py')}
    seal.launcher.verify_current_sources(expected, proof, reader)
    target.write_text('x = 2\n')
    with pytest.raises(ValueError, match='Actual original project source changed'):
        seal.launcher.verify_current_sources(expected, proof, reader)
    changed = reader(tmp_path)
    expected['source_inventory']['t'] = changed
    proof['projects'][str(tmp_path)] = changed
    with pytest.raises(ValueError, match='Actual target source changed'):
        seal.launcher.verify_current_sources(expected, proof, reader)
