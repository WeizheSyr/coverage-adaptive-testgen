from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    'branch_gates', Path(__file__).parents[1] / 'scripts/evaluate-branch-elimination-gates.py')
assert SPEC and SPEC.loader
G = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(G)


def fixture():
    plans, runs, contexts, requests = [], [], [], []
    for module in range(6):
        for strategy in sorted(G.ARMS):
            for repeat in range(5):
                c = dict(project_root=f'/project{module}', target_file='subject.py',
                         qualname=None, strategy=strategy, repeat=repeat)
                rid = G.digest(c)[:24]
                plans.append(c)
                runs.append(dict(run_id=rid, project=c['project_root'], module='subject.py',
                                 qualname=None, strategy=strategy, repeat=repeat, requests=2,
                                 coverage_denominators={'line': 30, 'branch': 20}))
                for index, phase in enumerate(('initial', 'after_rotation')):
                    sites = [{'path': 'subject.py', 'line': i} for i in range(1, 11)]
                    edges = [dict(**s, end=s['line'] + delta) for s in sites for delta in (1, 2)]
                    remaining = sites if index == 0 else sites[:-1]
                    remaining_edges = [e for e in edges if e['line'] <= len(remaining)]
                    row = dict(run_id=rid, context_index=index, strategy=strategy,
                               original_strategy=strategy, module_id=G.key(c), module='subject.py',
                               qualname=None, phase=phase, mode='actual', active_request_count=1,
                               history_occurrence_count=1, excluded_ambiguous_active_request_count=0,
                               excluded_ambiguous_history_occurrence_count=0,
                               branch_size=dict(schema_version='original-branch-exposure-v1',
                                    original=dict(decisions=10, alternatives=20, decision_sites=sites,
                                                  branch_targets=edges),
                                    source_and_anchors=dict(decisions=len(remaining),
                                        alternatives=len(remaining_edges), decision_sites=remaining,
                                        branch_targets=remaining_edges),
                                    requested_retention=dict(total=1, retained_count=1,
                                        branches=[dict(target=edges[0], status='retained', source_evidence=True,
                                                       positive_destination_evidence=True)]), ambiguities=[]))
                    contexts.append(row)
                    requests.append(dict(request_id=f'{rid}-{index}', **{k: row[k] for k in (
                        'run_id', 'context_index', 'strategy', 'original_strategy', 'module_id', 'phase', 'mode')}))
    gate = dict(runs=runs, coverage_tolerance_pp=5, summary=dict(coverage_gate_decision='pass', input_gate_decision='robust_fail',
                                      coverage_metrics={k: {'status': 'pass', 'difference_pp': 0.0} for k in ('line', 'branch')}),
                source_gate_status='fail')
    decomp = dict(mode='actual', contexts=contexts, requests=requests, skipped=[])
    return plans, decomp, gate


def adaptive_row(d, phase='initial'):
    return next(r for r in d['contexts'] if r['strategy'] == 'adaptive' and r['phase'] == phase)


def test_exact_ten_percent_boundary_and_old_efficiency_fail_not_veto():
    result = G.evaluate(*fixture())
    assert result['decision'] == 'pass'
    assert result['macro_original_alternative_reduction'] == .1
    assert result['secondary_existing_gates']['summary']['input_gate_decision'] == 'robust_fail'
    assert result['phases']['after_rotation']['contexts'] == 30
    assert result['retention'] == {'contexts': 60, 'retained': 60, 'requested': 60}


@pytest.mark.parametrize('failure', ['retention', 'mapping', 'attribution', 'coverage_na'])
def test_fail_closed(failure):
    plans, d, gate = fixture()
    row = adaptive_row(d)
    if failure == 'retention':
        row['branch_size']['requested_retention']['retained_count'] = 0
        row['branch_size']['requested_retention']['branches'][0]['status'] = 'not_retained'
    elif failure == 'mapping':
        row['branch_size']['ambiguities'] = ['unknown rendered coordinate']
    elif failure == 'attribution':
        d['skipped'].append({'reason': 'unknown_prompt_linkage', 'request_id': 'unknown'})
    else:
        gate['summary']['coverage_gate_decision'] = 'unresolved_missing_coverage'
        gate['summary']['coverage_metrics']['branch']['status'] = 'unresolved_missing_coverage'
    assert G.evaluate(plans, d, gate)['decision'] == 'fail'


def test_missing_module_rejected():
    plans, d, gate = fixture()
    with pytest.raises(ValueError, match='120-cell'):
        G.evaluate(plans[:100], d, gate)
    gate['runs'].pop()
    with pytest.raises(ValueError, match='run IDs'):
        G.evaluate(plans, d, gate)


def test_no_postgain_zero_contribution_keeps_six_denominator():
    plans, d, gate = fixture()
    for row in d['contexts']:
        if row['module_id'].startswith('/project0::'):
            row['phase'] = 'initial'
    for row in d['requests']:
        if row['module_id'].startswith('/project0::'):
            row['phase'] = 'initial'
    result = G.evaluate(plans, d, gate)
    assert result['decision'] == 'fail'
    assert result['fixed_module_denominator'] == 6
    assert result['macro_original_alternative_reduction'] == pytest.approx(.5 / 6)
    module = result['modules'][0]
    assert module['status'] == 'no_postgain_opportunity'
    assert module['postgain_context_instance']['observed_reduction_rate'] is None
    assert module['decision_contribution'] == 0


def test_structural_zero_also_keeps_six_denominator():
    plans, d, gate = fixture()
    for run in gate['runs']:
        if run['project'] == '/project0':
            run['coverage_denominators']['branch'] = 0
    for row in d['contexts']:
        if row['module_id'].startswith('/project0::'):
            b = row['branch_size']
            for name in ('original', 'source_and_anchors'):
                b[name] = dict(decisions=0, alternatives=0, decision_sites=[], branch_targets=[])
            b['requested_retention'] = dict(total=0, retained_count=0, branches=[])
    result = G.evaluate(plans, d, gate)
    assert result['modules'][0]['status'] == 'structural_na'
    assert result['macro_original_alternative_reduction'] == pytest.approx(.5 / 6)
    assert result['decision'] == 'fail'


def test_counterfactual_and_missing_requests_cannot_pass():
    plans, d, gate = fixture()
    d['mode'] = 'counterfactual'
    with pytest.raises(ValueError, match='Actual sent'):
        G.evaluate(plans, d, gate)
    d['mode'] = 'actual'
    d['requests'].pop()
    with pytest.raises(ValueError, match='request weights'):
        G.evaluate(plans, d, gate)


def test_reduction_counts_require_all_original_outgoing_alternatives():
    plans, d, gate = fixture()
    b = adaptive_row(d)['branch_size']['source_and_anchors']
    b['branch_targets'].pop()
    b['alternatives'] -= 1
    with pytest.raises(ValueError, match='all alternatives'):
        G.evaluate(plans, d, gate)


def test_stale_evidence_rejected(tmp_path):
    evidence = tmp_path / 'checkpoint.json'
    evidence.write_text('{}')
    hashes = {str(evidence): G.file_hash(evidence)}
    G.verify_hashes(hashes)
    evidence.write_text('{"changed": true}')
    with pytest.raises(ValueError, match='Stale evidence'):
        G.verify_hashes(hashes)


def test_context_ratio_of_sums_not_request_weighted_primary():
    plans, d, gate = fixture()
    row = adaptive_row(d, 'after_rotation')
    request = next(r for r in d['requests'] if r['run_id'] == row['run_id'] and r['context_index'] == 1)
    for index in range(9):
        extra = copy.deepcopy(request)
        extra['request_id'] += f'-repair-{index}'
        d['requests'].append(extra)
    row['active_request_count'] += 9
    next(r for r in gate['runs'] if r['run_id'] == row['run_id'])['requests'] += 9
    assert G.evaluate(plans, d, gate)['macro_original_alternative_reduction'] == .1


def test_contradictory_retention_evidence_rejected():
    plans, d, gate = fixture()
    adaptive_row(d)['branch_size']['requested_retention']['branches'][0]['source_evidence'] = False
    with pytest.raises(ValueError, match='lacks required original evidence'):
        G.evaluate(plans, d, gate)


def test_relaxed_coverage_and_protocol_threshold_rejected():
    plans, d, gate = fixture()
    gate['coverage_tolerance_pp'] = 10
    with pytest.raises(ValueError, match='exactly 5'):
        G.evaluate(plans, d, gate)
    gate['coverage_tolerance_pp'] = 5
    gate['summary']['coverage_metrics']['branch']['difference_pp'] = -6
    assert G.evaluate(plans, d, gate)['decision'] == 'fail'
    protocol = {'evaluation_plan': {'branch_reduction_threshold': .05}}
    with pytest.raises(ValueError, match='thresholds differ'):
        G.validate_protocol(protocol)


def test_original_checkpoint_recomputation_rejects_emptied_retention(tmp_path):
    from dataclasses import asdict

    from adaptive_testgen.context import build_context
    from adaptive_testgen.evaluation.branch_size import measure_branch_size
    from adaptive_testgen.schema import Coverage, Target

    source = 'def f(x):\n    if x:\n        return 1\n    return 0\n'
    path = tmp_path / 'subject.py'
    path.write_text(source)
    targets = {Target('subject.py', 2, 3), Target('subject.py', 2, 4)}
    view = build_context(source, None, targets, 'adaptive', path='subject.py')
    metric = measure_branch_size(source, None, view, targets, targets, path='subject.py')
    coverage = Coverage(targets).to_dict()
    state = {'config': {'project_root': str(tmp_path), 'target_file': 'subject.py', 'qualname': None},
             'initial_coverage': coverage, 'contexts': [{'view': asdict(view),
                'requested_targets': coverage['universe'], 'coverage_snapshot': coverage}]}
    row = {'run_id': 'r', 'context_index': 0, 'qualname': None, 'phase': 'initial', 'branch_size': metric}
    decomposition = {'contexts': [row], 'input_hashes': {str(path): G.file_hash(path)}}
    G.verify_context_metrics(decomposition, {'r': state})
    row['branch_size'] = copy.deepcopy(metric)
    row['branch_size']['requested_retention'] = dict(total=0, retained_count=0, branches=[], rate=None)
    with pytest.raises(ValueError, match='differs from original checkpoint'):
        G.verify_context_metrics(decomposition, {'r': state})


def test_exact_audit_population_and_request_attribution_bound():
    d = {'contexts': [{'run_id': 'r', 'context_index': 0}],
         'requests': [{'request_id': 'q', 'run_id': 'r', 'context_index': 0}]}
    audit = {'contexts': [{'run_id': 'r', 'context_index': 0, 'status': 'sent_exact'}],
             'requests': [{'request_id': 'q', 'run_id': 'r', 'active_context_index': 0,
                           'match_status': 'exact_unique'}]}
    G.verify_audit_links(d, [audit])
    d['requests'][0]['context_index'] = 1
    with pytest.raises(ValueError, match='request attribution'):
        G.verify_audit_links(d, [audit])
