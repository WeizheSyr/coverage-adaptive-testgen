"""End-to-end offline formal inference rejects tampered gates and matrices."""
from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

import pytest

from adaptive_testgen.generation.engine import RunConfig, config_dict
from adaptive_testgen.runtime.budget import Prices
from adaptive_testgen.schema import Coverage, ExecutionResult, Target, Usage, stable_hash


def load_script(name):
    path = Path(__file__).parents[1] / 'scripts' / name
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def campaign(tmp_path):
    formal = load_script('analyze-formal-core.py')
    helper = load_script('evaluate-elimination-gates.py')
    plans, results = [], []
    prices = Prices()
    limits = {'usd': 200, 'calls': 10000, 'tokens': 100000000, 'wall_seconds': 2592000}
    ledger = {'runs': {}, 'requests': {}, 'limits': limits, 'prices': asdict(prices),
              'signature': stable_hash({'limits': limits, 'prices': asdict(prices)})}
    provenance = {}
    for project in range(12):
        for module in range(2):
            target = f'm{module}.py'
            for strategy in ('full', 'cfg', 'legacy_backward', 'adaptive'):
                for repeat in range(3):
                    config = config_dict(RunConfig(project_root=f'/sut/p{project}', target_file=target,
                                              strategy=strategy, repeat=repeat, support_policy='shared_full',
                                              model_identity='gpt-6-luna:none'))
                    rid = stable_hash(config)[:24]
                    coverage = Coverage({Target(target, 1)}, {Target(target, 1)})
                    execution = ExecutionResult('passed', coverage, details={'measurement_schema': 'canonical-source-v2'})
                    result = {'schema_version': 1, 'run_id': rid, 'config': config,
                              'fingerprints': {'config': stable_hash(config), 'project': {target: 'original'},
                                               'generator': {'commit': 'frozen'}, 'environment': 'env'},
                              'coverage': coverage.to_dict(), 'initial_coverage': Coverage(coverage.universe).to_dict(),
                              'valid': True, 'measurement_schema': 'canonical-source-v2',
                              'final_execution': execution.to_dict(), 'wall_seconds': 1, 'stop_reason': 'all_covered',
                              'candidates': [{'accepted': True, 'outcome': 'passed', 'round': 0, 'session': 0}], 'accepted_count': 1}
                    plans.append(config)
                    results.append(result)
                    path = tmp_path / 'results' / rid / 'result.json'
                    write(path, result)
                    provenance[str(path)] = digest(path)
                    ledger['runs'][rid] = {}
                    usage = Usage(input_tokens=50 if strategy == 'adaptive' else 100, output_tokens=1)
                    payload = {'model': 'gpt-6-luna', 'input': [], 'max_output_tokens': 2048}
                    reservation = len(json.dumps(payload, ensure_ascii=False).encode()) + 512 + 2048
                    ledger['requests'][rid] = {'run_id': rid, 'status': 'completed', 'purpose': 'generation',
                                              'reserved_tokens': reservation, 'reserved_usd': .001,
                                              'usage': asdict(usage), 'actual_usd': prices.cost(usage)}
                    write(tmp_path / 'audits' / (rid + '.json'),
                          {'run_id': rid, 'request_id': rid, 'status': 'completed', 'request': payload,
                           'purpose': 'generation', 'usage': asdict(usage),
                           'operation_id': stable_hash({'run_id': rid, 'purpose': 'generation', 'payload': payload})})
    ledger_path = tmp_path / 'ledger.json'
    write(ledger_path, ledger)
    provenance[str(ledger_path)] = digest(ledger_path)
    gate = helper.evaluate(plans, results, {}, ledger, tmp_path / 'audits')
    gate['provenance'] = provenance
    write(tmp_path / 'gate.json', gate)
    write(tmp_path / 'expected.json', {'runs': plans})
    return formal, gate, tmp_path


def invoke(campaign, monkeypatch, *, gate=True):
    formal, _, root = campaign
    monkeypatch.setattr(sys, 'argv', ['analyze-formal-core.py', '--gate', str(root / 'gate.json'),
                                    '--expected-core', str(root / 'expected.json'), '--output', str(root / 'output.json'),
                                    '--results', str(root / 'results'), '--ledger', str(root / 'ledger.json'),
                                    '--audit-dir', str(root / 'audits')])
    if not gate:
        monkeypatch.setattr(sys, 'argv', [sys.argv[0], *sys.argv[3:]])
    formal.main()
    return json.loads((root / 'output.json').read_text())


def test_cli_reconciles_full_fixed_matrix(campaign, monkeypatch):
    result = invoke(campaign, monkeypatch)
    assert result['project_count'] == 12 and result['module_count'] == 24
    assert result['input']['known_only_ratio'] == .5 and result['joint_success']
    assert result['coverage']['branch']['status'] == 'structural_na'


@pytest.mark.parametrize('field,value', [('known_input_tokens', 1), ('project', '/different'),
                                        ('unknown_input_bound', 100), ('valid', False)])
def test_gate_row_changes_cannot_hide_behind_unchanged_provenance(campaign, monkeypatch, field, value):
    _, gate, root = campaign
    gate['runs'][0][field] = value
    write(root / 'gate.json', gate)
    with pytest.raises(ValueError, match='reconstruction'):
        invoke(campaign, monkeypatch)
    assert not (root / 'output.json').exists()


def test_cli_rejects_changed_repeat_design_before_raw_analysis(campaign, monkeypatch):
    _, _, root = campaign
    expected = json.loads((root / 'expected.json').read_text())
    for config in expected['runs']:
        if config['repeat'] == 2:
            config['repeat'] = 3
    write(root / 'expected.json', expected)
    with pytest.raises(ValueError, match='arms or repeats'):
        invoke(campaign, monkeypatch)


def test_cli_rejects_changed_raw_config_even_with_updated_provenance(campaign, monkeypatch):
    _, gate, root = campaign
    path = next((root / 'results').glob('*/result.json'))
    raw = json.loads(path.read_text())
    raw['config']['repeat'] = 20
    write(path, raw)
    gate['provenance'][str(path)] = digest(path)
    write(root / 'gate.json', gate)
    with pytest.raises(ValueError, match='identity'):
        invoke(campaign, monkeypatch)


def test_zero_full_usage_without_gate_remains_undefined(campaign, monkeypatch):
    _, _, root = campaign
    ledger = json.loads((root / 'ledger.json').read_text())
    full_ids = {json.loads(p.read_text())['run_id'] for p in (root / 'results').glob('*/result.json')
                if json.loads(p.read_text())['config']['strategy'] == 'full'}
    for rid in full_ids:
        ledger['requests'].pop(rid)
        (root / 'audits' / (rid + '.json')).unlink()
    write(root / 'ledger.json', ledger)
    result = invoke(campaign, monkeypatch, gate=False)
    assert result['input']['status'] == 'undefined_zero_denominator'
    assert not result['joint_success']
    assert result['run_count'] == 288 and result['strict_report_row_count'] == 288


@pytest.mark.parametrize('bad', ['schema', 'execution'])
def test_unsupported_final_coverage_fails_before_inference(campaign, monkeypatch, bad):
    _, _, root = campaign
    path = next((root / 'results').glob('*/result.json'))
    raw = json.loads(path.read_text())
    if bad == 'schema':
        raw['final_execution']['details']['measurement_schema'] = 'old'
    else:
        raw['final_execution']['coverage']['covered'] = []
    write(path, raw)
    with pytest.raises(ValueError, match='canonical|Final execution'):
        invoke(campaign, monkeypatch, gate=False)


def test_unknown_payload_reservation_must_match(campaign, monkeypatch):
    _, _, root = campaign
    ledger = json.loads((root / 'ledger.json').read_text())
    rid = next(iter(ledger['requests']))
    ledger['requests'][rid] = {'run_id': rid, 'status': 'unknown', 'reserved_tokens': 1, 'reserved_usd': .001}
    write(root / 'ledger.json', ledger)
    write(root / 'audits' / (rid + '.json'), {'request_id': rid, 'run_id': rid, 'status': 'unknown',
                                            'request': {'max_output_tokens': 2048, 'input': []}})
    with pytest.raises(ValueError, match='reservation'):
        invoke(campaign, monkeypatch, gate=False)


@pytest.mark.parametrize('failure', ['missing', 'extra', 'duplicate', 'pending'])
def test_core_audit_join_requires_complete_unique_terminal_evidence(campaign, monkeypatch, failure):
    _, _, root = campaign
    path = next((root / 'audits').glob('*.json'))
    audit = json.loads(path.read_text())
    if failure == 'missing':
        path.unlink()
    elif failure == 'extra':
        audit['request_id'] = 'unregistered-request'
        write(root / 'audits/unregistered-request.json', audit)
    elif failure == 'duplicate':
        write(root / 'audits/duplicate.json', audit)
    else:
        ledger = json.loads((root / 'ledger.json').read_text())
        ledger['requests'][audit['request_id']]['status'] = 'pending'
        write(root / 'ledger.json', ledger)
    with pytest.raises(ValueError):
        invoke(campaign, monkeypatch, gate=False)
    assert not (root / 'output.json').exists()
