#!/usr/bin/env python3
"""Offline elimination gates; stdlib only, no execution or provider calls."""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from pathlib import Path
from typing import Any


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read(path: Path) -> Any:
    return json.loads(path.read_text())


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_matrix(planned: list[dict[str, Any]], results: list[dict[str, Any]]) -> None:
    if not planned or len(planned) != len(results):
        raise ValueError("Missing or extra planned result cells")
    used: set[str] = set()
    cells: set[tuple[Any, ...]] = set()
    groups: dict[tuple[Any, ...], dict[str, set[int]]] = {}
    for plan in planned:
        matches = [r for r in results if all(r['config'].get(k) == v for k, v in plan.items())]
        if len(matches) != 1:
            raise ValueError("Missing or ambiguous planned result cell")
        result = matches[0]
        config, rid = result['config'], result['run_id']
        if rid in used or rid != digest(config)[:24]:
            raise ValueError("Duplicate or invalid original run ID")
        used.add(rid)
        key = (config['project_root'], config['target_file'], config.get('qualname'))
        cell = (*key, config['strategy'], config['repeat'])
        if cell in cells:
            raise ValueError("Duplicate module/strategy/repeat cell (separate budget campaigns)")
        cells.add(cell)
        groups.setdefault(key, {}).setdefault(config['strategy'], set()).add(config['repeat'])
    reference = next(iter(groups.values()))
    if not {'full', 'adaptive'} <= reference.keys():
        raise ValueError("Full and adaptive arms required")
    repeats = reference['full']
    if any(set(arms) != set(reference) or any(r != repeats for r in arms.values())
           for arms in groups.values()):
        raise ValueError("Missing planned arms or unequal repeat sets")


def ratio_bounds(a: int, f: int, au: int, fu: int) -> dict[str, float]:
    if f <= 0 or min(a, au, fu) < 0:
        raise ValueError("Input ratio undefined: nonpositive full known input or negative usage")
    return {'known_only_ratio': a / f, 'ratio_lower_bound': a / (f + fu),
            'ratio_upper_bound': (a + au) / f}


def decision(lower: float, upper: float) -> str:
    return 'robust_fail' if lower >= 1 else ('robust_pass' if upper < 1 else 'unresolved_missing_usage')


def evaluate(planned: list[dict[str, Any]], results: list[dict[str, Any]],
             analysis: dict[str, Any], ledger: dict[str, Any], audit_dir: Path,
             tolerance_pp: float = 5, source_threshold: float = .10,
             rows_only: bool = False) -> dict[str, Any]:
    validate_matrix(planned, results)
    if tolerance_pp < 0 or not 0 <= source_threshold <= 1:
        raise ValueError('Invalid gate thresholds')
    ids = {r['run_id'] for r in results}
    if not ids <= ledger['runs'].keys():
        raise ValueError('Expected run absent from ledger registration')
    rows, unknown = [], []
    universes: dict[tuple[Any, ...], str] = {}
    for result in results:
        c, rid = result['config'], result['run_id']
        requests = [(k, r) for k, r in ledger['requests'].items() if r['run_id'] == rid]
        known, bound, total_bound = 0, 0, 0
        for request_id, request in requests:
            usage = request.get('usage')
            if usage is not None:
                value = usage['input_tokens']
                if not isinstance(value, int) or value < 0:
                    raise ValueError('Invalid observed input usage')
                known += value
                continue
            audit_path = audit_dir / f'{request_id}.json'
            audit = read(audit_path)
            if audit['run_id'] != rid or audit['request_id'] != request_id:
                raise ValueError('Unknown request audit identity mismatch')
            payload = audit['request']
            ib = len(json.dumps(payload, ensure_ascii=False).encode()) + 512
            ob = payload['max_output_tokens']
            if ib + ob != request['reserved_tokens']:
                raise ValueError('Unknown reservation does not match exact payload')
            bound += ib
            total_bound += request['reserved_tokens']
            unknown.append({'run_id': rid, 'request_id': request_id, 'input_bound': ib,
                            'reserved_total_tokens': request['reserved_tokens'],
                            'audit_path': str(audit_path), 'audit_sha256': file_hash(audit_path)})
        coverage = result['coverage']
        universe_items = {digest(t) for t in coverage['universe']}
        covered_items = {digest(t) for t in coverage['covered']}
        if len(universe_items) != len(coverage['universe']) or len(covered_items) != len(coverage['covered']) or not covered_items <= universe_items:
            raise ValueError('Invalid coverage target sets')
        key = (c['project_root'], c['target_file'], c.get('qualname'))
        canonical = digest(sorted(coverage['universe'], key=lambda x: json.dumps(x, sort_keys=True)))
        if key in universes and universes[key] != canonical:
            raise ValueError('Coverage universe differs across comparison cells')
        universes[key] = canonical
        rates, denominators, statuses = {}, {}, {}
        for name, branch in [('line', False), ('branch', True)]:
            denominator = sum((t['end'] is not None) == branch for t in coverage['universe'])
            numerator = sum((t['end'] is not None) == branch for t in coverage['covered'])
            denominators[name] = denominator
            statuses[name] = ('structural_na' if denominator == 0 else
                              'observed' if result['valid'] else 'unresolved_missing_coverage')
            rates[name] = numerator / denominator if denominator and result['valid'] else None
        rows.append({'run_id': rid, 'project': key[0], 'module': key[1], 'qualname': key[2],
                     'strategy': c['strategy'], 'repeat': c['repeat'], 'known_input_tokens': known,
                     'unknown_input_bound': bound, 'unknown_total_token_bound': total_bound,
                     'requests': len(requests), 'unknown_requests': sum(r.get('usage') is None for _, r in requests),
                     'valid': result['valid'], 'coverage': rates,
                     'coverage_denominators': denominators, 'coverage_status': statuses,
                     'coverage_universe_sha256': canonical})
    if rows_only:
        return {'runs': rows, 'unknown_requests': unknown}
    modules = []
    for key in sorted(universes, key=str):
        arms = {}
        for strategy in sorted({r['strategy'] for r in rows}):
            cell = [r for r in rows if (r['project'], r['module'], r['qualname']) == key and r['strategy'] == strategy]
            arms[strategy] = {field: sum(r[field] for r in cell) for field in
                              ['known_input_tokens', 'unknown_input_bound', 'unknown_total_token_bound', 'requests', 'unknown_requests']}
            arms[strategy]['repeats'] = len(cell)
            arms[strategy]['mean_known_input_per_run'] = arms[strategy]['known_input_tokens'] / len(cell)
            arms[strategy]['coverage'] = {metric: statistics.mean(r['coverage'][metric] for r in cell)
                                         if all(r['coverage'][metric] is not None for r in cell) else None
                                         for metric in ['line', 'branch']}
            arms[strategy]['coverage_denominators'] = cell[0]['coverage_denominators']
            arms[strategy]['coverage_status'] = {
                metric: ('structural_na' if cell[0]['coverage_denominators'][metric] == 0 else
                         'observed' if all(r['coverage_status'][metric] == 'observed' for r in cell)
                         else 'unresolved_missing_coverage')
                for metric in ['line', 'branch']}
        a, f = arms['adaptive'], arms['full']
        modules.append({'project': key[0], 'module': key[1], 'qualname': key[2], 'arms': arms,
                        'coverage_universe_sha256': universes[key],
                        'coverage_denominators': a['coverage_denominators'],
                        **ratio_bounds(a['known_input_tokens'], f['known_input_tokens'], a['unknown_input_bound'], f['unknown_input_bound'])})
    summary = {key: statistics.mean(m[key] for m in modules) for key in
               ['known_only_ratio', 'ratio_lower_bound', 'ratio_upper_bound']}
    summary['input_gate_decision'] = decision(summary['ratio_lower_bound'], summary['ratio_upper_bound'])
    coverage_metrics = {}
    for metric in ['line', 'branch']:
        applicable = [m for m in modules if m['coverage_denominators'][metric] > 0]
        structural = [m for m in modules if m['coverage_denominators'][metric] == 0]
        pairs = [(m['arms']['adaptive']['coverage'][metric], m['arms']['full']['coverage'][metric])
                 for m in applicable]
        unresolved = [m for m in applicable if any(
            m['arms'][arm]['coverage_status'][metric] != 'observed' for arm in ['adaptive', 'full'])]
        diff = (statistics.mean((a - f) * 100 for a, f in pairs)
                if pairs and not unresolved else None)
        status = ('structural_na' if not applicable else 'unresolved_missing_coverage'
                  if unresolved else 'pass' if diff >= -tolerance_pp else 'fail')
        summary[f'{metric}_difference_pp'] = diff
        def identity(m: dict[str, Any]) -> dict[str, Any]:
            return {k: m[k] for k in ['project', 'module', 'qualname']}

        coverage_metrics[metric] = {
            'status': status, 'difference_pp': diff,
            'applicable_module_count': len(applicable),
            'structural_na_module_count': len(structural),
            'unresolved_module_count': len(unresolved),
            'structural_na_modules': [identity(m) for m in structural],
            'unresolved_modules': [identity(m) for m in unresolved]}
    statuses = [value['status'] for value in coverage_metrics.values()]
    if 'unresolved_missing_coverage' in statuses:
        coverage_decision = 'unresolved_missing_coverage'
    elif all(status == 'structural_na' for status in statuses):
        coverage_decision = 'unresolved_no_applicable_metrics'
    elif 'fail' in statuses:
        coverage_decision = 'fail'
    else:
        coverage_decision = 'pass_applicable_metrics' if 'structural_na' in statuses else 'pass'
    summary['coverage_gate_decision'] = coverage_decision
    summary['coverage_metrics'] = coverage_metrics
    totals = {s: {k: sum(r[k] for r in rows if r['strategy'] == s) for k in
                  ['known_input_tokens', 'unknown_input_bound', 'requests', 'unknown_requests']}
              for s in ['adaptive', 'full']}
    a, f = totals['adaptive'], totals['full']
    pooled = {**ratio_bounds(a['known_input_tokens'], f['known_input_tokens'], a['unknown_input_bound'], f['unknown_input_bound']), 'totals': totals}
    legacy = []
    if all('legacy_backward' in m['arms'] for m in modules):
        for m in modules:
            a, b = m['arms']['adaptive'], m['arms']['legacy_backward']
            legacy.append({'project': m['project'], 'module': m['module'],
                           **ratio_bounds(a['known_input_tokens'], b['known_input_tokens'],
                                          a['unknown_input_bound'], b['unknown_input_bound'])})
    secondary_legacy = {key: statistics.mean(m[key] for m in legacy) for key in
                        ['known_only_ratio', 'ratio_lower_bound', 'ratio_upper_bound']} if legacy else {}
    secondary_legacy['modules'] = legacy
    source = [r for r in analysis.get('reduction_state_populations', {}).get('adaptive', {}).get('module_macro_ratios', [])
              if r['strategy'] == 'adaptive' and r['phase'] == 'after_gain']
    source_rows = [{**r, 'gate_decision': ('unresolved_no_opportunity' if r['macro_source_ratio_of_sums'] is None or not r['eligible_modules']
                                        else 'pass' if r['macro_source_ratio_of_sums'] <= 1 - source_threshold else 'fail')} for r in source]
    return {'schema_version': 1, 'summary': summary, 'modules': modules, 'runs': rows,
            'unknown_requests': unknown, 'pooled_secondary': pooled,
            'adaptive_vs_legacy_secondary': secondary_legacy,
            'adaptive_own_postgain_source_gates': source_rows,
            'source_gate_status': 'available' if source_rows else 'unresolved_missing_analysis',
            'coverage_tolerance_pp': tolerance_pp, 'source_reduction_threshold': source_threshold,
            'bounds_note': 'Admissible reservation envelopes, not confidence intervals. Unknown usage ranges from zero to byte+512 input reservation; observed usage is never replaced. Source gates use verified upstream same-state analysis, not a new execution.'}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['protocol', 'results', 'analysis', 'ledger', 'audit-dir', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--coverage-tolerance-pp', type=float, default=5)
    parser.add_argument('--source-reduction-threshold', type=float, default=.10)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    files = sorted(args.results.glob('*/result.json'))
    analysis = read(args.analysis)
    results = [read(p) for p in files]
    if analysis.get('partial') is not False or analysis.get('observed_results') != len(results):
        raise ValueError('Analysis is incomplete or has a different result count')
    if analysis.get('protocol_sha256') != file_hash(args.protocol) or analysis.get('ledger_sha256') != file_hash(args.ledger):
        raise ValueError('Analysis protocol/ledger identity mismatch')
    if Path(analysis['generation_results']).resolve() != args.results.resolve():
        raise ValueError('Analysis uses a different generation result directory')
    if any(p.parent.name != result['run_id'] for p, result in zip(files, results, strict=True)):
        raise ValueError('Result directory disagrees with original run ID')
    out = evaluate(read(args.protocol)['runs'], results, analysis, read(args.ledger), args.audit_dir,
                   args.coverage_tolerance_pp, args.source_reduction_threshold)
    out['provenance'] = {str(p): file_hash(p) for p in [args.protocol, args.analysis, args.ledger, *files]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as stream:
        json.dump(out, stream, indent=2)
        stream.write('\n')
    print(json.dumps(out['summary'], indent=2))


if __name__ == '__main__':
    main()
