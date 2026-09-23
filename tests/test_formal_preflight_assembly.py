"""Preflight reuse requires actual identity evidence, never relabeled passed flags."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('preflight_assembly', Path(__file__).parents[1]/'scripts/assemble-formal-preflight.py')
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def write(path, value):
    path.write_text(json.dumps(value))
    return str(path), module.file_hash(path)


def test_recursive_evidence_and_bracketed_change(tmp_path):
    leaf = tmp_path/'leaf.txt'
    leaf.write_text('source')
    child, sha = write(tmp_path/'child.json', {'evidence_hashes': {str(leaf): module.file_hash(leaf)}})
    parent, _ = write(tmp_path/'parent.json', {'evidence_hashes': {child: sha}})
    evidence = module.Evidence()
    evidence.bind(parent)
    assert set(evidence.finish()) == {str(leaf), child, parent}
    leaf.write_text('changed')
    with pytest.raises(ValueError, match='changed during'):
        evidence.finish()
    with pytest.raises(ValueError, match='Changed evidence'):
        module.Evidence().bind(parent)


def test_historical_refs_not_live_links_but_declared_evidence_is_checked(tmp_path):
    # Old input configs embedded in a snapshot may have later versions; only the
    # snapshot's explicit transitive evidence graph declares reusable bytes.
    parent, _ = write(tmp_path/'parent.json', {'historical': {'path': str(tmp_path/'gone.json'), 'sha256': 'a'*64}})
    e = module.Evidence()
    e.bind(parent)
    assert len(e.finish()) == 1


def provenance():
    return {'commit': 'a'*40, 'dirty': False, 'source_files': {f'src/{i}.py': str(i) for i in range(49)}}


@pytest.mark.parametrize('change', ['source', 'dirty', 'missing', 'short_commit'])
def test_source_equivalence_rejects_method_change(change):
    current, old = provenance(), provenance()
    if change == 'source':
        old['source_files']['src/0.py'] = 'changed'
    elif change == 'dirty':
        old['dirty'] = True
    elif change == 'missing':
        old['source_files'].pop('src/0.py')
    else:
        old['commit'] = 'abc'
    with pytest.raises(ValueError, match='49-source'):
        module.source_equivalent(current, old)


def test_new_script_commit_can_reuse_identical_generation_source():
    current, old = provenance(), provenance()
    current['commit'] = 'b'*40
    module.source_equivalent(current, old)


def capacity():
    runs, rows = [], []
    for i in range(192):
        config = {'setting': i, 'repeat': 0}
        ids = []
        for repeat in range(3):
            c = dict(config, repeat=repeat)
            rid = module.digest(c)[:24]
            ids.append(rid)
            runs.append({'run_id': rid, 'runner_kind': 'engine', 'config': c,
                         'target_id': str(i), 'treatment': 'test', 'repeat': repeat})
        rows.append({'config': config, 'setting_id': module.digest({'setting': i}),
                     'run_ids': ids, 'target_id': str(i), 'treatment': 'test',
                     'passed': True, 'checks': {'capacity': True}})
    return {'runs': runs}, {'distinct_settings': 192, 'rows': rows}


def test_capacity_exact_576_ids_and_repeat_omission_identity():
    expected, proof = capacity()
    module.capacity_population(expected, proof, lambda x: x)
    proof['rows'][0]['run_ids'][0] = proof['rows'][1]['run_ids'][0]
    with pytest.raises(ValueError):
        module.capacity_population(expected, proof, lambda x: x)


def test_capacity_changed_config_not_excused_by_passed():
    expected, proof = capacity()
    expected['runs'][0]['config']['max_tokens'] = 1
    with pytest.raises(ValueError, match='configuration'):
        module.capacity_population(expected, proof, lambda x: x)


def test_target_population_rejects_missing_or_failed():
    targets = {str(i): {'project_root': '/p', 'target_file': f'{i}.py'} for i in range(24)}
    rows = [dict(t, target_id=i, passed=True) for i, t in targets.items()]
    module.target_rows(rows, targets, 'import')
    with pytest.raises(ValueError, match='Incomplete'):
        module.target_rows(rows[:-1], targets, 'import')
    rows[0]['passed'] = False
    with pytest.raises(ValueError, match='Failed'):
        module.target_rows(rows, targets, 'import')


def test_payload_reservation_recomputed_not_boolean():
    import hashlib
    payload = {'model': 'gpt-6-luna', 'reasoning': {'effort': 'none'}, 'max_output_tokens': 2048,
               'temperature': 0, 'store': False, 'input': []}
    serialized = json.dumps(payload, ensure_ascii=False).encode()
    ib = len(serialized)+512
    prices = {'input_per_million': .1, 'cache_write_per_million': .125, 'output_per_million': .5}
    row = {'config': {'max_tokens': 125000, 'max_usd': .15, 'max_calls': 12}, 'run_ids': ['a'],
           'payload_sha256': module.digest(payload), 'serialized_payload_sha256': hashlib.sha256(serialized).hexdigest(),
           'input_byte_bound': ib, 'output_bound': 2048, 'total_initial_reservation': ib+2048,
           'reserved_usd': (ib*.125+2048*.5)/1e6}
    record = {'payload': payload, 'config': copy.deepcopy(row['config']), 'run_ids': ['a']}
    module.validate_payload(row, record, prices)
    row['reserved_usd'] = 0
    with pytest.raises(ValueError, match='arithmetic'):
        module.validate_payload(row, record, prices)


@pytest.mark.parametrize('change', [None, 'content', 'origin', 'files', 'empty'])
def test_native_replay_candidate_count_na_requires_exact_persisted_suite(tmp_path, change):
    artifact = tmp_path/'adaptation-result.json'
    artifact.write_text('{}')
    suite = {'test_one.py': 'def test_one(): assert True\n'}
    suite_path = tmp_path/'accepted_suite.json'
    suite_path.write_text(json.dumps(suite))
    evidence = module.Evidence()
    evidence.bind(suite_path)
    canonical = {'accepted_count': None, 'native_accepted_test_files': ['test_one.py'],
                 'original_native_artifact': {'path': str(artifact), 'sha256': module.file_hash(artifact)}}
    inspected = {'suite': copy.deepcopy(suite)}
    if change == 'content':
        inspected['suite']['test_one.py'] = 'different code'
    elif change == 'origin':
        canonical['original_native_artifact']['sha256'] = '0'*64
    elif change == 'files':
        canonical['native_accepted_test_files'] = ['other.py']
    elif change == 'empty':
        inspected['suite'] = {}
    if change is None:
        module.validate_native_suite(canonical, artifact, tmp_path/'result.json', inspected, evidence)
        assert canonical['accepted_count'] is None
    else:
        with pytest.raises(ValueError):
            module.validate_native_suite(canonical, artifact, tmp_path/'result.json', inspected, evidence)


@pytest.mark.parametrize('change', [None, 'missing', 'extra', 'ambiguous', 'alias', 'row'])
def test_import_project_name_inventory_maps_only_via_exact_metadata(change):
    targets = {'a': {'project': 'one', 'project_root': '/sources/one'},
               'b': {'project': 'two', 'project_root': '/sources/two'}}
    proof = {'projects': {'one': {'a.py': 'h1'}, 'two': {'b.py': 'h2'}},
             'rows': [dict(t) for t in targets.values()]}
    if change == 'missing':
        proof['projects'].pop('two')
    elif change == 'extra':
        proof['projects']['other'] = {}
    elif change == 'ambiguous':
        targets['c'] = {'project': 'one', 'project_root': '/different'}
    elif change == 'alias':
        targets['b']['project_root'] = '/sources/one'
    elif change == 'row':
        proof['rows'][0]['project_root'] = '/different'
    if change is None:
        assert module.import_project_inventory(targets, proof) == {
            '/sources/one': {'a.py': 'h1'}, '/sources/two': {'b.py': 'h2'}}
    else:
        with pytest.raises(ValueError):
            module.import_project_inventory(targets, proof)
