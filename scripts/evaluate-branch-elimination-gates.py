#!/usr/bin/env python3
"""Offline V8 branch-exposure gate. No execution, provider calls, or ledger writes."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path
from typing import Any

PHASES = ('initial', 'after_gain', 'after_rotation')
ARMS = {'full', 'cfg', 'legacy_backward', 'adaptive'}


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key(config: dict[str, Any]) -> str:
    return config['project_root'] + '::' + config['target_file']


def integer(value: Any) -> int:
    if type(value) is not int or value < 0:
        raise ValueError('Invalid nonnegative count')
    return value


def counts(rows: list[dict[str, Any]], weight: str | None = None) -> dict[str, Any]:
    before = after = decisions_before = decisions_after = 0
    for row in rows:
        n = integer(row[weight]) if weight else 1
        b = row['branch_size']
        before += n * b['original']['alternatives']
        after += n * b['source_and_anchors']['alternatives']
        decisions_before += n * b['original']['decisions']
        decisions_after += n * b['source_and_anchors']['decisions']
    return {'contexts': len(rows), 'active_requests': sum(r['active_request_count'] for r in rows),
            'before_alternatives': before, 'after_alternatives': after,
            'deleted_alternatives': before - after,
            'before_decision_coordinates': decisions_before,
            'after_decision_coordinates': decisions_after,
            'observed_reduction_rate': (before - after) / before if before else None}


def validate_branch(value: dict[str, Any]) -> None:
    if value.get('schema_version') != 'original-branch-exposure-v1':
        raise ValueError('Missing or unsupported branch metric')
    sets = {}
    for part in ('original', 'source_and_anchors'):
        p = value[part]
        sites = {(s['path'], s['line']) for s in p['decision_sites']}
        edges = {(s['path'], s['line'], s['end']) for s in p['branch_targets']}
        if (len(sites) != integer(p['decisions']) or len(edges) != integer(p['alternatives'])
                or len(sites) != len(p['decision_sites']) or len(edges) != len(p['branch_targets'])
                or {(p, line) for p, line, _ in edges} != sites):
            raise ValueError('Branch counts disagree with original-coordinate sets')
        sets[part] = (sites, edges)
    sites, edges = sets['original']
    exposed, remaining = sets['source_and_anchors']
    if not exposed <= sites or remaining != {e for e in edges if e[:2] in exposed}:
        raise ValueError('Exposure must retain all alternatives at each exposed source')
    retention = value['requested_retention']
    branches = retention['branches']
    if (integer(retention['total']) != len(branches)
            or integer(retention['retained_count']) != sum(b['status'] == 'retained' for b in branches)
            or len({digest(b['target']) for b in branches}) != len(branches)):
        raise ValueError('Inconsistent requested retention counts')
    if any(b['status'] == 'retained' and (b.get('source_evidence') is not True
            or (b['target']['end'] > 0 and b.get('positive_destination_evidence') is not True)
            or (b['target']['end'] <= 0 and b.get('symbolic_exit_identity_preserved') is not True))
            for b in branches):
        raise ValueError('Retained branch lacks required original evidence')
    if any((b['target']['path'], b['target']['line'], b['target']['end']) not in edges for b in branches):
        raise ValueError('Requested branch outside original scoped universe')


def evaluate(planned: list[dict[str, Any]], decomposition: dict[str, Any],
             gate: dict[str, Any]) -> dict[str, Any]:
    """planned contains complete canonical configs, not abbreviated CLI configs."""
    if gate.get('coverage_tolerance_pp') != 5:
        raise ValueError('Coverage tolerance must be exactly 5 percentage points')
    plans = {digest(c)[:24]: c for c in planned}
    modules = sorted({key(c) for c in planned})
    if len(planned) != 120 or len(plans) != 120 or len(modules) != 6:
        raise ValueError('Expected complete 120-cell, six-module matrix')
    for module in modules:
        cells = [(c['strategy'], c['repeat']) for c in planned if key(c) == module]
        if set(cells) != {(s, r) for s in ARMS for r in range(5)} or len(cells) != 20:
            raise ValueError('Missing or duplicate module/arm/repeat cell')
    if any(c.get('qualname') is not None for c in planned):
        raise ValueError('Module-scope protocol required')
    runs = {r['run_id']: r for r in gate['runs']}
    if len(gate['runs']) != 120 or set(runs) != set(plans):
        raise ValueError('Coverage/usage gate missing planned run IDs')
    for rid, c in plans.items():
        r = runs[rid]
        if (r['project'], r['module'], r.get('qualname'), r['strategy'], r['repeat']) != (
                c['project_root'], c['target_file'], None, c['strategy'], c['repeat']):
            raise ValueError('Coverage run/config identity mismatch')
    if decomposition.get('mode') != 'actual':
        raise ValueError('Actual sent decomposition required, not counterfactual')
    issues = []
    for skipped in decomposition.get('skipped', []):
        if skipped.get('reason') != 'constructed_not_sent':
            issues.append({'kind': 'unresolved_attribution', 'record': skipped})
    contexts = {}
    for row in decomposition['contexts']:
        rid = row['run_id']
        if rid not in plans:
            raise ValueError('Unexpected decomposition run')
        c = plans[rid]
        if (row['mode'] != 'actual' or row['strategy'] != c['strategy']
                or row['original_strategy'] != c['strategy'] or row['module_id'] != key(c)
                or row['module'] != c['target_file'] or row['phase'] not in PHASES):
            raise ValueError('Stale or counterfactual context identity')
        ident = (rid, row['context_index'])
        if ident in contexts:
            raise ValueError('Duplicate sent context')
        contexts[ident] = row
        validate_branch(row['branch_size'])
        for field in ('active_request_count', 'history_occurrence_count',
                      'excluded_ambiguous_active_request_count', 'excluded_ambiguous_history_occurrence_count'):
            integer(row[field])
        if row['excluded_ambiguous_active_request_count'] or row['excluded_ambiguous_history_occurrence_count']:
            issues.append({'kind': 'ambiguous_context_link', 'run_id': rid, 'context_index': ident[1]})
        if row['strategy'] == 'adaptive':
            b = row['branch_size']
            if b['ambiguities']:
                issues.append({'kind': 'ambiguous_branch_mapping', 'run_id': rid, 'context_index': ident[1],
                               'details': b['ambiguities']})
            if b['requested_retention']['retained_count'] != b['requested_retention']['total']:
                issues.append({'kind': 'requested_branch_lost', 'run_id': rid, 'context_index': ident[1]})
    request_ids = set()
    per_context: Counter = Counter()
    per_run: Counter = Counter()
    for request in decomposition['requests']:
        ident = (request['run_id'], request['context_index'])
        if request['request_id'] in request_ids or ident not in contexts:
            raise ValueError('Duplicate request or request missing exact sent context')
        row = contexts[ident]
        if any(request[k] != row[k] for k in ('mode', 'strategy', 'original_strategy', 'module_id', 'phase')):
            raise ValueError('Request/context identity mismatch')
        request_ids.add(request['request_id'])
        per_context[ident] += 1
        per_run[ident[0]] += 1
    if any(per_context[ident] != r['active_request_count'] for ident, r in contexts.items()):
        raise ValueError('Context request weights inconsistent with exact linked requests')
    if any(per_run[rid] != integer(r['requests']) for rid, r in runs.items()):
        issues.append({'kind': 'missing_or_ambiguous_requests', 'runs': [rid for rid, r in runs.items()
                       if per_run[rid] != r['requests']]})
    rows = [r for r in contexts.values() if r['strategy'] == 'adaptive']
    output_modules, fractions = [], []
    for module in modules:
        module_runs = [r for rid, r in runs.items() if key(plans[rid]) == module]
        denominators = {r['coverage_denominators']['branch'] for r in module_runs}
        if len(denominators) != 1:
            raise ValueError('Inconsistent original module branch universe')
        denominator = integer(next(iter(denominators)))
        chosen = [r for r in rows if r['module_id'] == module]
        post = [r for r in chosen if r['phase'] != 'initial' and r['active_request_count'] > 0]
        for row in chosen:
            if row['qualname'] is None and row['branch_size']['original']['alternatives'] != denominator:
                raise ValueError('Module context branch universe differs from coverage universe')
        total = counts(post)
        if denominator == 0 and total['before_alternatives']:
            raise ValueError('Structural zero module has contextual branches')
        before, deleted = total['before_alternatives'], total['deleted_alternatives']
        fraction = Fraction(deleted, before) if before and denominator else Fraction(0)
        fractions.append(fraction)
        output_modules.append({'module_id': module, 'original_module_branch_alternatives': denominator,
            'status': 'structural_na' if not denominator else 'no_postgain_opportunity' if not before else 'observed',
            'decision_contribution': float(fraction), 'postgain_context_instance': total,
            'postgain_request_weighted_secondary': counts(post, 'active_request_count'),
            'phases': {p: counts([r for r in chosen if r['phase'] == p]) for p in PHASES}})
    macro = sum(fractions, Fraction(0)) / 6
    branch_pass = macro >= Fraction(1, 10)
    coverage = gate['summary']['coverage_gate_decision']
    coverage_pass = coverage in ('pass', 'pass_applicable_metrics')
    metrics = gate['summary'].get('coverage_metrics', {})
    if (set(metrics) != {'line', 'branch'}
            or not any(v['status'] == 'pass' for v in metrics.values())
            or any(v['status'] not in ('pass', 'structural_na') for v in metrics.values())
            or any(v['status'] == 'pass' and (not isinstance(v.get('difference_pp'), (int, float))
                or not v['difference_pp'] >= -5) for v in metrics.values())):
        coverage_pass = False
    retention = [r['branch_size']['requested_retention'] for r in rows]
    post = [r for r in rows if r['phase'] != 'initial' and r['active_request_count'] > 0]
    return {'schema_version': 'branch-elimination-gates-v1', 'planned_runs': 120, 'fixed_module_denominator': 6,
            'threshold': .10, 'macro_original_alternative_reduction': float(macro),
            'branch_gate': 'pass' if branch_pass else 'fail', 'coverage_gate': coverage,
            'attribution_gate': 'pass' if not issues else 'fail',
            'decision': 'pass' if branch_pass and coverage_pass and not issues else 'fail',
            'retention': {'contexts': len(rows), 'retained': sum(r['retained_count'] for r in retention),
                          'requested': sum(r['total'] for r in retention)},
            'modules': output_modules, 'pooled_postgain_secondary': counts(post),
            'phases': {p: counts([r for r in rows if r['phase'] == p]) for p in PHASES}, 'issues': issues,
            'secondary_existing_gates': {'summary': gate['summary'], 'source_gate_status': gate.get('source_gate_status')},
            'weighting': 'Six-module macro of context-instance ratio-of-sums; own adaptive active sent after_gain and after_rotation; source plus anchors. No opportunity and structural NA contribute zero. Requests are secondary. No billed-efficiency veto.'}


def verify_hashes(mapping: dict[str, str]) -> None:
    if not mapping:
        raise ValueError('Missing immutable evidence hashes')
    for name, expected in mapping.items():
        if file_hash(Path(name)) != expected:
            raise ValueError('Stale evidence: ' + name)


def validate_protocol(protocol: dict[str, Any]) -> None:
    required = {
        'branch_definition': 'original-branch-exposure-v1',
        'branch_reduction_threshold': .10, 'target_retention_required': 1.0,
        'coverage_macro_line_difference_min_percentage_points': -5.0,
        'coverage_macro_branch_difference_min_percentage_points': -5.0,
        'primary_scope': 'source_and_anchors',
        'primary_population': 'actually_sent_adaptive_after_gain_and_after_rotation_context_instances',
        'primary_aggregation': 'sum_counts_within_module_then_fixed_module_macro',
        'no_postgain_opportunity_decision_contribution': 0.0,
        'structural_zero_branch_decision_contribution': 0.0,
    }
    if any(protocol.get('evaluation_plan', {}).get(k) != v for k, v in required.items()):
        raise ValueError('Protocol branch definition, population or thresholds differ from V8')


def verify_audit_links(decomposition: dict[str, Any], audits: list[dict[str, Any]]) -> None:
    contexts: set[tuple[str, int]] = set()
    requests: dict[str, tuple[str, int]] = {}
    for audit in audits:
        contexts.update((r['run_id'], r['context_index']) for r in audit['contexts']
                        if r['status'] == 'sent_exact')
        for r in audit['requests']:
            if r['match_status'] != 'exact_unique':
                continue
            if r['request_id'] in requests:
                raise ValueError('Duplicate exact request across input audits')
            requests[r['request_id']] = (r['run_id'], r['active_context_index'])
    actual_contexts = {(r['run_id'], r['context_index']) for r in decomposition['contexts']}
    actual_requests = {r['request_id']: (r['run_id'], r['context_index'])
                       for r in decomposition['requests']}
    if not audits or contexts != actual_contexts or requests != actual_requests:
        raise ValueError('Decomposition differs from exact sent audit population or request attribution')


def verify_context_metrics(decomposition: dict[str, Any], states: dict[str, Any]) -> None:
    """Recompute exposure from original sources and checkpoint views, not summary counts."""
    from adaptive_testgen.evaluation.branch_size import measure_branch_size
    from adaptive_testgen.schema import ContextView, Coverage
    for row in decomposition['contexts']:
        state = states[row['run_id']]
        saved = state['contexts'][row['context_index']]
        c = state['config']
        source_path = (Path(c['project_root']) / c['target_file']).resolve()
        if decomposition['input_hashes'].get(str(source_path)) != file_hash(source_path):
            raise ValueError('Original source missing from decomposition evidence')
        requested = Coverage.from_dict({'universe': saved['requested_targets'], 'covered': []}).universe
        snapshot = Coverage.from_dict(saved['coverage_snapshot'])
        if not requested <= snapshot.missing:
            raise ValueError('Requested criteria outside original missing coverage')
        qualname = saved.get('active_target', {}).get('qualname', c.get('qualname'))
        phase = ('after_rotation' if saved.get('reason') == 'criterion_rotation' else
                 'initial' if row['context_index'] == 0 else 'after_gain')
        if row['qualname'] != qualname or row['phase'] != phase:
            raise ValueError('Context phase/scope differs from checkpoint')
        expected = measure_branch_size(source_path.read_text(), qualname, ContextView(**saved['view']),
            Coverage.from_dict(state['initial_coverage']).universe, requested,
            path=c['target_file'], anchors=saved.get('target_anchors'))
        if digest(expected) != digest(row['branch_size']):
            raise ValueError('Branch metric differs from original checkpoint evidence')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', required=True, type=Path)
    parser.add_argument('--decomposition', required=True, type=Path)
    parser.add_argument('--gate', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    protocol, decomposition, gate = [json.loads(p.read_text()) for p in
                                    (args.protocol, args.decomposition, args.gate)]
    validate_protocol(protocol)
    from adaptive_testgen.generation.engine import RunConfig, config_dict
    planned = [config_dict(RunConfig(**c)) for c in protocol['runs']]
    verify_hashes(gate['provenance'])
    verify_hashes(decomposition['input_hashes'])
    gate_paths = {str(Path(p).resolve()): h for p, h in gate['provenance'].items()}
    if gate_paths.get(str(args.protocol.resolve())) != file_hash(args.protocol):
        raise ValueError('Coverage gate not bound to exact expected protocol')
    plans = {digest(c)[:24]: c for c in planned}
    results = {}
    for name in gate['provenance']:
        if Path(name).name != 'result.json':
            continue
        result = json.loads(Path(name).read_text())
        rid = result['run_id']
        if rid in results or rid not in plans or result['config'] != plans[rid]:
            raise ValueError('Result evidence differs from exact matrix')
        generator = result['fingerprints']['generator']
        if generator['dirty'] or generator['commit'] != protocol['runtime_commit']:
            raise ValueError('Result generator differs from frozen protocol runtime')
        results[rid] = result
    if set(results) != set(plans):
        raise ValueError('Coverage gate lacks complete hash-bound result evidence')
    checkpoints = {}
    audits = []
    for name in decomposition['input_hashes']:
        if Path(name).suffix != '.json':
            continue
        value = json.loads(Path(name).read_text())
        if isinstance(value, dict) and {'ledger_path', 'runs', 'contexts', 'requests'} <= value.keys():
            audits.append(value)
        if isinstance(value, dict) and isinstance(value.get('state'), dict) and 'config' in value['state']:
            state = value['state']
            if value.get('sha256') != digest(state):
                raise ValueError('Invalid checkpoint state checksum')
            c = state['config']
            rid = digest(c)[:24]
            if rid not in plans or c != plans[rid]:
                raise ValueError('Checkpoint configuration differs from exact matrix')
            if rid in checkpoints:
                raise ValueError('Duplicate checkpoint for planned run')
            if state.get('result') != results[rid]:
                raise ValueError('Checkpoint is incomplete or differs from completed result')
            if state['run_id'] != rid or state['fingerprints'] != results[rid]['fingerprints']:
                raise ValueError('Checkpoint/result source, environment, or runtime identity mismatch')
            universe = state['initial_coverage']['universe']
            canonical = digest(sorted(universe, key=lambda x: json.dumps(x, sort_keys=True)))
            gate_row = next(r for r in gate['runs'] if r['run_id'] == rid)
            if canonical != gate_row['coverage_universe_sha256']:
                raise ValueError('Checkpoint original universe differs from coverage gate')
            checkpoints[rid] = state
    if set(checkpoints) != set(plans):
        raise ValueError('Decomposition evidence lacks all 120 exact checkpoint identities')
    verify_audit_links(decomposition, audits)
    verify_context_metrics(decomposition, checkpoints)
    out = evaluate(planned, decomposition, gate)
    out['provenance'] = {str(p.resolve()): file_hash(p) for p in
                         (args.protocol, args.decomposition, args.gate, Path(__file__))}
    out['decomposition_runtime'] = decomposition['runtime']
    out['evidence_hashes_verified'] = True
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as handle:
        json.dump(out, handle, indent=2, sort_keys=True)
        handle.write('\n')


if __name__ == '__main__':
    main()
