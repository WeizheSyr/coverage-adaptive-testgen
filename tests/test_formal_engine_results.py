"""All-strategy engine endpoint normalization; no fabricated formal campaign outcomes."""
import copy
import importlib.util
from pathlib import Path

import pytest

from adaptive_testgen.generation.engine import RunConfig, config_dict

spec = importlib.util.spec_from_file_location('formal_engine_rows', Path(__file__).parents[1]/'scripts/normalize-formal-engine-results.py')
normalizer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(normalizer)


def fixture(tmp_path, strategy='full'):
    source = tmp_path/'m.py'
    source.write_text('value = 1\n')
    kwargs = {'compression': {'model_revision': 'a'*40}} if strategy == 'llmlingua2' else {}
    config = config_dict(RunConfig(str(tmp_path), 'm.py', strategy=strategy, **kwargs))
    rid = normalizer.digest(config)[:24]
    runtime = {'commit': 'a'*40, 'dirty': False, 'source_files': {'module': 'b'*64}}
    target = {'path': 'm.py', 'line': 1, 'end': None}
    coverage = {'universe': [target], 'covered': [target]}
    fp = {'config': normalizer.digest(config), 'generator': runtime, 'project': {'m.py': 'c'*64}, 'environment': 'env'}
    candidate = {'accepted': True, 'filename': 'test_m.py', 'code': 'assert True'}
    execution = {'outcome': 'passed', 'coverage': copy.deepcopy(coverage), 'details': {
        'measurement_schema': 'canonical-source-v2', 'source_unchanged': True,
        'canonical_source_hashes': {'m.py': 'c'*64},
        'replay': [{'outcome': 'passed', 'coverage': copy.deepcopy(coverage)} for _ in range(2)]}}
    result = {'run_id': rid, 'config': config, 'fingerprints': fp, 'valid': True,
              'coverage': coverage, 'initial_coverage': {'universe': [target], 'covered': []},
              'accepted_count': 1, 'candidates': [candidate], 'final_execution': execution, 'stop_reason': 'budget'}
    state = {'run_id': rid, 'config': config, 'fingerprints': fp, 'result': result,
             'candidates': result['candidates'], 'suite': {'test_m.py': candidate['code']},
             'coverage': coverage, 'initial_coverage': result['initial_coverage']}
    envelope = {'state': state, 'sha256': normalizer.digest(state)}
    module = {'project_root': str(tmp_path), 'target_file': 'm.py', 'source_sha256': 'c'*64,
              'source_inventory': fp['project'], 'environment_fingerprint': 'env',
              'universe_sha256': normalizer.legacy.coverage_universe_hash(result)}
    usage = {'run_id': rid, 'arm': 'adaptive', 'calls': 3, 'input_tokens': 100,
             'unknown_input_bound': 20, 'output_tokens': 15, 'unknown_output_bound': 7,
             'cost_interval_usd': [.01, .02], 'unknown_requests': ['unknown']}
    plan = {'run_id': rid, 'config': config, 'repeat': 0}
    return plan, result, envelope, module, runtime, usage


def refresh(args):
    args[2]['sha256'] = normalizer.digest(args[2]['state'])


@pytest.mark.parametrize('strategy', ['full', 'cfg', 'adaptive', 'legacy_backward', 'dependency', 'llmlingua2'])
def test_all_strategies_and_unknown_usage(tmp_path, strategy):
    row = normalizer.normalize_endpoint(*fixture(tmp_path, strategy))
    assert row['coverage']['line'] == {'covered': 1, 'total': 1}
    assert row['coverage']['branch'] == {'covered': 0, 'total': 0}
    assert row['usage']['input_tokens'] == [100, 120]
    assert row['usage']['output_tokens'] == [15, 22]
    assert row['usage']['total_tokens'] == [115, 142]
    assert row['unknown_request_ids'] == ['unknown']


def test_invalid_endpoint_kept_not_zero_imputed(tmp_path):
    args = fixture(tmp_path)
    args[1]['valid'] = False
    args[1]['final_execution'] = None
    refresh(args)
    row = normalizer.normalize_endpoint(*args)
    assert row['valid'] is False and row['validity'] == 'invalid_coverage_na'
    assert row['coverage'] == {'line': {'covered': None, 'total': 1}, 'branch': {'covered': None, 'total': 0}}
    assert row['usage']['calls'] == 3


def make_empty(args):
    result, state = args[1], args[2]['state']
    result.update(accepted_count=0, candidates=[], final_execution=None, coverage=copy.deepcopy(result['initial_coverage']))
    state.update(candidates=[], suite={}, coverage=result['coverage'])
    refresh(args)


def test_valid_empty_requires_exact_inventory_without_fabricated_replay(tmp_path):
    args = fixture(tmp_path)
    make_empty(args)
    row = normalizer.normalize_endpoint(*args)
    assert row['validity'] == 'valid_empty' and row['coverage']['line']['covered'] == 0
    args[2]['state']['suite']['unexpected.py'] = 'assert False'
    refresh(args)
    with pytest.raises(ValueError, match='suite'):
        normalizer.normalize_endpoint(*args)


@pytest.mark.parametrize('change', ['checksum', 'state_identity', 'result_config', 'runtime', 'environment',
                                   'source_inventory', 'universe', 'extra_covered', 'duplicate_target',
                                   'one_replay', 'final_coverage', 'measurement_source', 'noncanonical',
                                   'accepted_count', 'suite_code', 'usage_id', 'typed_validity'])
def test_malformed_evidence_rejected(tmp_path, change):
    args = fixture(tmp_path)
    plan, r, envelope, module, runtime, usage = args
    if change == 'checksum':
        envelope['sha256'] = 'wrong'
    elif change == 'state_identity':
        envelope['state']['run_id'] = 'wrong'
    elif change == 'result_config':
        r['config'] = dict(r['config'], repeat=9)
    elif change == 'runtime':
        r['fingerprints']['generator'] = dict(runtime, commit='b'*40)
    elif change == 'environment':
        module['environment_fingerprint'] = 'wrong'
    elif change == 'source_inventory':
        module['source_inventory'] = {}
    elif change == 'universe':
        module['universe_sha256'] = 'wrong'
    elif change == 'extra_covered':
        r['coverage']['covered'].append({'path': 'm.py', 'line': 2, 'end': None})
    elif change == 'duplicate_target':
        r['coverage']['universe'].append(copy.deepcopy(r['coverage']['universe'][0]))
    elif change == 'one_replay':
        r['final_execution']['details']['replay'].pop()
    elif change == 'final_coverage':
        r['final_execution']['coverage']['covered'] = []
    elif change == 'measurement_source':
        r['final_execution']['details']['canonical_source_hashes'] = {'m.py': 'wrong'}
    elif change == 'noncanonical':
        r['final_execution']['details']['measurement_schema'] = 'other'
    elif change == 'accepted_count':
        r['accepted_count'] = 0
    elif change == 'suite_code':
        envelope['state']['suite']['test_m.py'] = 'assert False'
    elif change == 'usage_id':
        usage['run_id'] = 'wrong'
    else:
        r['valid'] = 1
    if change != 'checksum':
        refresh(args)
    with pytest.raises(ValueError):
        normalizer.normalize_endpoint(*args)


def test_salvage_exact_admission_code_preserved(tmp_path):
    args = fixture(tmp_path)
    args[1]['candidates'][0]['admission_code'] = 'assert 1 == 1'
    args[2]['state']['suite']['test_m.py'] = 'assert 1 == 1'
    refresh(args)
    assert normalizer.normalize_endpoint(*args)['valid']


def test_original_empty_coverage_contradiction_rejected(tmp_path):
    args = fixture(tmp_path)
    make_empty(args)
    args[2]['state']['initial_coverage'] = {'universe': [], 'covered': []}
    refresh(args)
    with pytest.raises(ValueError, match='empty'):
        normalizer.normalize_endpoint(*args)
