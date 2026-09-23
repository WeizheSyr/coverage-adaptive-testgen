#!/usr/bin/env python3
"""Project-cluster primary inference from an independently reconciled core gate audit."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

import numpy as np


def summarize(gate, *, draws=20000, seed=20270901, tolerance=5.0):
    """Keep whole projects, all repeats and structural NA; never success-filter."""
    if draws < 1 or tolerance < 0:
        raise ValueError('Invalid inference settings')
    cells = defaultdict(lambda: defaultdict(list))
    identities = set()
    for row in gate['runs']:
        key = (row['project'], row['module'], row.get('qualname'))
        identity = (*key, row['strategy'], row['repeat'])
        if identity in identities:
            raise ValueError('Duplicate module/arm/repeat')
        identities.add(identity)
        cells[key][row['strategy']].append(row)
    if not cells:
        raise ValueError('No core observations')
    modules = []
    reference = None
    for key, arms in sorted(cells.items(), key=lambda x: str(x[0])):
        pattern = {s: {r['repeat'] for r in rows} for s, rows in arms.items()}
        if not {'adaptive', 'full'} <= pattern.keys():
            raise ValueError('Missing primary arm')
        if reference is None:
            reference = pattern
        if pattern != reference or any(v != pattern['full'] for v in pattern.values()):
            raise ValueError('Missing planned repeats or arms')
        hashes = {r['coverage_universe_sha256'] for rows in arms.values() for r in rows}
        if len(hashes) != 1:
            raise ValueError('Changed coverage universe')
        a, f = arms['adaptive'], arms['full']
        values = []
        for rows in (a, f):
            for r in rows:
                if any(not isinstance(r[k], int) or r[k] < 0 for k in ['known_input_tokens', 'unknown_input_bound', 'unknown_requests']):
                    raise ValueError('Invalid usage')
                if bool(r['unknown_input_bound']) != bool(r['unknown_requests']):
                    raise ValueError('Unknown count and bound disagree')
            values.append((sum(r['known_input_tokens'] for r in rows),
                           sum(r['unknown_input_bound'] for r in rows)))
        (ak, au), (fk, fu) = values
        input_values = [ak / fk, ak / (fk + fu), (ak + au) / fk] if fk > 0 else None
        m = {'project': key[0], 'module': key[1], 'qualname': key[2],
             'known_input': {'adaptive': ak, 'full': fk}, 'unknown_input_bounds': {'adaptive': au, 'full': fu},
             'input': input_values, 'input_status': 'observed_or_bounded' if fk > 0 else 'undefined_zero_denominator',
             'unknown_requests': sum(r['unknown_requests'] for r in a + f), 'coverage': {}}
        for metric in ('line', 'branch'):
            denominators = {r['coverage_denominators'][metric] for rows in arms.values() for r in rows}
            if len(denominators) != 1 or next(iter(denominators)) < 0:
                raise ValueError('Changed or invalid denominator')
            denominator = next(iter(denominators))
            if denominator == 0:
                status, value = 'structural_na', None
            elif any(r['coverage_status'][metric] != 'observed' or r['coverage'][metric] is None or not r['valid'] for r in a + f):
                status, value = 'unresolved_missing_coverage', None
            else:
                if any(not 0 <= r['coverage'][metric] <= 1 for r in a + f):
                    raise ValueError('Invalid coverage rate')
                status = 'observed'
                value = 100 * (mean(r['coverage'][metric] for r in a) - mean(r['coverage'][metric] for r in f))
            m['coverage'][metric] = {'status': status, 'difference_pp': value, 'denominator': denominator}
        modules.append(m)
    names = sorted({m['project'] for m in modules})
    projects = []
    for name in names:
        members = [m for m in modules if m['project'] == name]
        p = {'project': name, 'module_count': len(members), 'input': None, 'coverage': {}}
        if all(m['input'] is not None for m in members):
            p['input'] = [mean(m['input'][i] for m in members) for i in range(3)]
        for metric in ('line', 'branch'):
            applicable = [m['coverage'][metric] for m in members if m['coverage'][metric]['status'] != 'structural_na']
            unresolved = any(m['status'] != 'observed' for m in applicable)
            p['coverage'][metric] = {'applicable_modules': len(applicable),
                'status': 'structural_na' if not applicable else 'unresolved_missing_coverage' if unresolved else 'observed',
                'difference_pp': mean(m['difference_pp'] for m in applicable) if applicable and not unresolved else None}
        projects.append(p)
    indices = np.random.Generator(np.random.PCG64(seed)).integers(0, len(projects), size=(draws, len(projects)))
    output = {'projects': projects, 'modules': modules, 'project_count': len(projects),
              'module_count': len(modules), 'run_count': len(gate['runs']),
              'repeats': sorted(reference['full']),
              'primary_request_count': sum(r.get('requests', 0) for r in gate['runs'] if r['strategy'] in {'adaptive', 'full'}),
              'bootstrap': {'draws': draws, 'seed': seed, 'generator': 'PCG64', 'numpy': np.__version__,
                  'project_order': names, 'indices_sha256': hashlib.sha256(indices.astype('<i8').tobytes()).hexdigest()},
              'coverage': {}}
    if any(p['input'] is None for p in projects):
        output['input'] = {'status': 'undefined_zero_denominator', 'interval': None, 'passes': False}
    else:
        values = np.array([p['input'] for p in projects])
        samples = values[indices].mean(axis=1)
        interval = [float(np.quantile(samples[:, 1], .025)), float(np.quantile(samples[:, 2], .975))]
        has_unknown = any(m['unknown_requests'] > 0 for m in modules)
        output['input'] = {'status': 'bounded_unknown_usage' if has_unknown else 'observed',
            'known_only_ratio': float(values[:, 0].mean()),
            'usage_bounds': [float(values[:, 1].mean()), float(values[:, 2].mean())],
            'interval': interval, 'interval_kind': 'sampling_and_usage_envelope' if has_unknown else 'percentile_95_ci',
            'passes': interval[1] < 1}
    applicable_passes = []
    unresolved = False
    for metric in ('line', 'branch'):
        rows = [p['coverage'][metric] for p in projects]
        observed = [r['difference_pp'] for r in rows if r['status'] == 'observed']
        record = {'applicable_projects': sum(r['status'] != 'structural_na' for r in rows),
                  'structural_na_projects': sum(r['status'] == 'structural_na' for r in rows),
                  'interval': None, 'passes': False, 'undefined_bootstrap_draws': 0}
        if any(r['status'] == 'unresolved_missing_coverage' for r in rows):
            record['status'] = 'unresolved_missing_coverage'
            unresolved = True
        elif not observed:
            record['status'] = 'structural_na'
        else:
            values = np.array([r['difference_pp'] if r['status'] == 'observed' else np.nan for r in rows])
            sampled = values[indices]
            counts = (~np.isnan(sampled)).sum(axis=1)
            missing = int((counts == 0).sum())
            record.update(difference_pp=mean(observed), undefined_bootstrap_draws=missing)
            if missing:
                record['status'] = 'unresolved_undefined_bootstrap_draws'
                unresolved = True
            else:
                estimates = np.nansum(sampled, axis=1) / counts
                record['interval'] = [float(np.quantile(estimates, .025)), float(np.quantile(estimates, .975))]
                record['status'] = 'observed'
                record['passes'] = record['interval'][0] > -tolerance
            applicable_passes.append(record['passes'])
        output['coverage'][metric] = record
    output['coverage_tolerance_pp'] = tolerance
    output['zero_pp_sensitivity'] = {metric: bool(record['interval'] is not None and record['interval'][0] > 0) for metric, record in output['coverage'].items()}
    output['coverage_joint_status'] = ('unresolved_missing_evidence' if unresolved else 'unresolved_no_applicable_metrics' if not applicable_passes else 'pass' if all(applicable_passes) else 'fail')
    output['joint_success'] = bool(output['input']['passes'] and applicable_passes and all(applicable_passes) and not unresolved)
    output['claim_scope'] = 'Only adaptive/full joint primary inference. Other arms exploratory; repeated runs are not independent projects.'
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--gate', type=Path, help='Optional independently generated audit to cross-check')
    p.add_argument('--expected-core', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--results', type=Path, required=True)
    p.add_argument('--ledger', type=Path, required=True)
    p.add_argument('--audit-dir', type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    gate = json.loads(args.gate.read_text()) if args.gate else None
    for path, digest in (gate['provenance'].items() if gate else []):
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != digest:
            raise ValueError('Changed gate provenance: ' + path)
    expected = json.loads(args.expected_core.read_text())['runs']
    from adaptive_testgen.generation.engine import RunConfig
    from adaptive_testgen.schema import stable_hash
    from dataclasses import asdict
    expected_configs = {stable_hash(asdict(RunConfig(**r)))[:24]: asdict(RunConfig(**r)) for r in expected}
    expected_ids = set(expected_configs)
    patterns = defaultdict(set)
    for c in expected_configs.values():
        patterns[(c['project_root'], c['target_file'], c['qualname'])].add((c['strategy'], c['repeat']))
        if c['history'] != 'reset' or c['support_policy'] != 'shared_full' or c['dependencies'] != 'prefetch':
            raise ValueError('Non-core settings')
    required = {(s, r) for s in ('full', 'cfg', 'legacy_backward', 'adaptive') for r in range(3)}
    if any(pattern != required for pattern in patterns.values()):
        raise ValueError('Changed formal arms or repeats')
    if len(expected) != 288 or len(expected_ids) != 288 or (gate is not None and expected_ids != {r['run_id'] for r in gate['runs']}):
        raise ValueError('Incomplete or mismatched formal core matrix')
    raw_results = []
    for rid, config in expected_configs.items():
        path = args.results / rid / 'result.json'
        if gate is not None and gate['provenance'].get(str(path)) != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError('Result absent from validated provenance')
        raw = json.loads(path.read_text())
        if raw['run_id'] != rid or raw['config'] != config:
            raise ValueError('Result identity differs from expected config')
        raw_results.append(raw)
    if gate is not None and gate['provenance'].get(str(args.ledger)) != hashlib.sha256(args.ledger.read_bytes()).hexdigest():
        raise ValueError('Ledger absent from gate provenance')
    ledger = json.loads(args.ledger.read_text())
    requests = {rid: row for rid, row in ledger['requests'].items() if row['run_id'] in expected_ids}
    audit_paths = []
    audit_ids = set()
    for path in sorted(args.audit_dir.glob('*.json')):
        audit = json.loads(path.read_text())
        if audit.get('run_id') not in expected_ids:
            continue
        rid = audit['request_id']
        if rid in audit_ids or rid not in requests or path.stem != rid:
            raise ValueError('Extra or duplicate core request audit')
        row = requests[rid]
        if row['run_id'] != audit['run_id'] or not isinstance(audit.get('request'), dict):
            raise ValueError('Request audit identity/payload mismatch')
        if row['status'] == 'pending':
            raise ValueError('Core request still pending')
        if row.get('usage') != audit.get('usage'):
            raise ValueError('Request usage differs from audit')
        audit_ids.add(rid)
        audit_paths.append(path)
    if audit_ids != set(requests):
        raise ValueError('Missing core request audit')
    helper = Path(__file__).with_name('evaluate-elimination-gates.py')
    spec = importlib.util.spec_from_file_location('gate_validation', helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    from adaptive_testgen.evaluation import build_report
    paths = [args.results / rid / 'result.json' for rid in sorted(expected_ids)]
    strict = build_report(paths, ledger_paths=(args.ledger,), audit_dirs=(args.audit_dir,),
                          expected_run_ids=sorted(expected_ids), bootstrap_samples=100)
    for raw in raw_results:
        execution = raw.get('final_execution')
        if execution is not None and raw['valid']:
            if execution.get('details', {}).get('measurement_schema') != 'canonical-source-v2':
                raise ValueError('Missing canonical final measurement proof')
    verified = module.evaluate(expected, raw_results, {}, json.loads(args.ledger.read_text()), args.audit_dir, rows_only=True)
    for key in (('runs', 'unknown_requests') if gate is not None else ()):
        actual = sorted(gate[key], key=lambda r: json.dumps(r, sort_keys=True))
        rebuilt = sorted(verified[key], key=lambda r: json.dumps(r, sort_keys=True))
        if actual != rebuilt:
            raise ValueError('Gate observations fail independent reconstruction: ' + key)
    result = summarize(verified)
    result['strict_report_row_count'] = len(strict['runs'])
    if result['project_count'] != 12 or result['module_count'] != 24 or any(p['module_count'] != 2 for p in result['projects']):
        raise ValueError('Changed formal project structure')
    result['provenance'] = {str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in ([args.expected_core, args.ledger, helper, Path(__file__)] + ([args.gate] if args.gate else []) + paths + audit_paths)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write('\n')
    print(json.dumps({k: result[k] for k in ('input', 'coverage', 'joint_success')}, indent=2))


if __name__ == '__main__':
    main()
