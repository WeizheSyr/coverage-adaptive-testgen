#!/usr/bin/env python3
"""Pure secondary-control arithmetic; inputs MUST already have verified raw provenance.

rows: [{run_id, valid, coverage:{line:{covered,total},branch:{covered,total}},
        usage:{calls,input_tokens:[lo,hi],output_tokens:[lo,hi],cost_usd:[lo,hi]}}]
Invalid coverage requires covered=null; structural zero requires total=0.
No API, raw-proof validation, significance test, or scientific pass gate is performed.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import mean, stdev
from typing import Any

import numpy as np

SEED = 20270901
REPS = 20000
USAGE = ('calls', 'input_tokens', 'output_tokens', 'total_tokens', 'cost_usd')
GROUPS = {
    ('core', 'core-full', 'core-cfg'): 24,
    ('core', 'core-full', 'core-legacy_backward'): 24,
    ('core', 'core-full', 'core-adaptive'): 24,
    ('prompt_only', 'core-adaptive', 'prompt_only'): 24,
    ('history', 'history-full-reset', 'history-full-retain'): 8,
    ('history', 'history-adaptive-reset', 'history-adaptive-retain'): 8,
    ('support', 'core-adaptive', 'adaptive-native-support'): 8,
    ('dependency', 'core-adaptive', 'adaptive-demand'): 8,
    ('dependency', 'core-adaptive', 'adaptive-hybrid'): 8,
    ('static_slice', 'core-adaptive', 'static_slice'): 8,
    ('llmlingua2', 'core-adaptive', 'llmlingua2'): 8,
}


DERIVED = {
    ('derived_adaptive_minus_legacy', 'core-legacy_backward', 'core-adaptive'),
    ('derived_full_minus_prompt_only', 'prompt_only', 'core-full'),
}


def derived_pairs(engine: dict[str, Any], strict: bool) -> dict[Any, Any]:
    """Join existing identities only; never alter declared control edges or rows."""
    result = {}
    for group in sorted(DERIVED):
        arms = []
        for label in group[1:]:
            selected = [r for r in engine.values() if r['treatment'] == label]
            indexed = {(r['project'], r['target_id'], r['repeat']): r['run_id'] for r in selected}
            require(len(indexed) == len(selected), 'Duplicate derived contrast cell')
            arms.append(indexed)
        if not strict and not all(arms):
            continue  # Generic arithmetic fixtures need not contain formal treatments.
        require(bool(arms[0]) and set(arms[0]) == set(arms[1]), 'Missing derived contrast pair')
        if strict:
            require(len(arms[0]) == 72 and len({k[1] for k in arms[0]}) == 24
                    and len({k[0] for k in arms[0]}) == 12
                    and {k[2] for k in arms[0]} == {0, 1, 2}, 'Wrong derived fixed population')
        result[group] = [(arms[0][key], arms[1][key]) for key in sorted(arms[0])]
    return result


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def integer(value: Any) -> bool:
    return type(value) is int and value >= 0


def interval(value: Any) -> list[float]:
    require(isinstance(value, list) and len(value) == 2 and all(
        type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in value)
        and value[0] <= value[1], 'Invalid nonnegative finite interval')
    return list(value)


def estimate(bounds: list[float] | None, status: str = 'defined') -> dict[str, Any]:
    return {'status': status, 'interval': bounds}


def combine(values: list[dict[str, Any]]) -> dict[str, Any]:
    """Structural NA is inapplicable, but every other undefined value propagates."""
    if any(v['status'] not in ('defined', 'structural_na') for v in values):
        return estimate(None, 'unresolved')
    usable = [v['interval'] for v in values if v['status'] == 'defined']
    if not usable:
        return estimate(None, 'structural_na')
    return estimate([mean(v[i] for v in usable) for i in range(2)])


def difference(t: list[float], c: list[float]) -> dict[str, Any]:
    return estimate([t[0] - c[1], t[1] - c[0]])


def ratio(t: list[float], c: list[float]) -> dict[str, Any]:
    if c[0] == 0:
        return estimate(None, 'undefined_zero_denominator')
    return estimate([t[0] / c[1], t[1] / c[0]])


def summed(values: list[list[float]]) -> list[float]:
    return [sum(v[i] for v in values) for i in range(2)]


def descriptive(values: list[list[float]]) -> dict[str, Any]:
    # Endpoint SD describes repeat heterogeneity of bounds, not uncertainty of usage.
    return {'n': len(values), 'mean_interval': [mean(v[i] for v in values) for i in range(2)],
            'endpoint_sample_sd': [stdev(v[i] for v in values) if len(values) > 1 else None
                                   for i in range(2)],
            'sd_scope': 'repeat lower/upper endpoints; not an unknown-usage confidence interval'}


def bootstrap(projects: dict[str, dict[str, Any]], draws: np.ndarray) -> dict[str, Any]:
    values = list(projects.values())
    endpoints = np.array([v['interval'] if v['status'] == 'defined' else [0., 0.] for v in values])
    applicable = np.array([v['status'] == 'defined' for v in values])
    unresolved = np.array([v['status'] not in ('defined', 'structural_na') for v in values])
    n = applicable[draws].sum(axis=1)
    bad = unresolved[draws].any(axis=1)
    good = (n > 0) & ~bad
    count = int(good.sum())
    # Do not silently condition an interval on draws that happened to be defined.
    quantiles = None
    if count == len(draws):
        samples = endpoints[draws].sum(axis=1) / n[:, None]
        quantiles = {'lower_endpoint': np.quantile(samples[:, 0], [.025, .975]).tolist(),
                     'upper_endpoint': np.quantile(samples[:, 1], [.025, .975]).tolist()}
    return {'draws': len(draws), 'defined_draws': count, 'unresolved_draws': int(bad.sum()),
            'structural_na_draws': int(((n == 0) & ~bad).sum()),
            'endpoint_percentiles_2_5_97_5': quantiles,
            'interpretation': 'project-cluster heterogeneity sensitivity, no population claim or decision gate'}


def validate(expected: dict[str, Any], rows: list[dict[str, Any]], strict: bool) -> tuple[dict[str, Any], dict[str, Any], dict[Any, Any]]:
    plans = {r['run_id']: r for r in expected['runs']}
    require(len(plans) == len(expected['runs']), 'Duplicate expected run ID')
    engine = {k: r for k, r in plans.items() if r['runner_kind'] == 'engine'}
    data = {r['run_id']: r for r in rows}
    require(len(data) == len(rows) and set(data) == set(engine), 'Missing, duplicate or extra normalized engine row')
    universes: dict[tuple[str, str], int] = {}
    for rid, row in data.items():
        require(type(row['valid']) is bool, 'Invalid validity flag')
        for metric in ('line', 'branch'):
            coverage = row['coverage'][metric]
            total, covered = coverage['total'], coverage['covered']
            require(integer(total), 'Invalid original coverage denominator')
            require((row['valid'] and integer(covered) and covered <= total)
                    or (not row['valid'] and covered is None), 'Invalid coverage must remain null, valid coverage must be bounded')
            key = (engine[rid]['target_id'], metric)
            require(key not in universes or universes[key] == total, 'Mismatched original universe denominator')
            universes[key] = total
        usage = row['usage']
        require(integer(usage['calls']), 'Invalid calls')
        for name in ('input_tokens', 'output_tokens', 'cost_usd'):
            interval(usage[name])
        total_tokens = [usage['input_tokens'][i] + usage['output_tokens'][i] for i in range(2)]
        require('total_tokens' not in usage or usage['total_tokens'] == total_tokens, 'Inconsistent total token interval')
    groups: dict[Any, list[Any]] = defaultdict(list)
    seen = set()
    for edge in expected['controls']:
        c, t = edge['control_run_id'], edge['treatment_run_id']
        require(c in engine and t in engine and c != t, 'Missing/nonengine/self control edge')
        require(all(engine[c][k] == engine[t][k] for k in ('project', 'target_id', 'repeat')), 'Unpaired control edge')
        identity = (edge['analysis'], c, t)
        require(identity not in seen, 'Duplicate control edge')
        seen.add(identity)
        group = (edge['analysis'], engine[c]['treatment'], engine[t]['treatment'])
        groups[group].append((c, t))
    for group, edges in groups.items():
        target_ids = {engine[c]['target_id'] for c, _ in edges}
        control_population = {r for r, p in engine.items() if p['treatment'] == group[1] and p['target_id'] in target_ids}
        treatment_population = {r for r, p in engine.items() if p['treatment'] == group[2] and p['target_id'] in target_ids}
        require({c for c, _ in edges} == control_population and {t for _, t in edges} == treatment_population,
                'Missing control edge within declared population')
        for target in target_ids:
            repeats = [engine[c]['repeat'] for c, _ in edges if engine[c]['target_id'] == target]
            expected_repeats = {p['repeat'] for p in engine.values() if p['target_id'] == target}
            require(len(repeats) == len(set(repeats)) and set(repeats) == expected_repeats, 'Missing/duplicate paired repeat')
    if strict:
        require(len(plans) == 648 and len(engine) == 576 and len(expected['controls']) == 456,
                'Expected complete 648/576/456 formal matrix')
        require(set(groups) == set(GROUPS), 'Missing/extra formal control group')
        for group, count in GROUPS.items():
            edges = groups[group]
            targets = {engine[c]['target_id'] for c, _ in edges}
            projects = {engine[c]['project'] for c, _ in edges}
            require(len(targets) == count and len(edges) == count * 3 and len(projects) == (12 if count == 24 else 8), 'Wrong fixed group population')
            require(all(len({engine[c]['target_id'] for c, _ in edges if engine[c]['project'] == p}) == (2 if count == 24 else 1) for p in projects), 'Wrong modules per project')
            require({engine[c]['repeat'] for c, _ in edges} == {0, 1, 2}, 'Wrong formal repeats')
        full = {engine[c]['target_id'] for c, _ in groups[('core', 'core-full', 'core-adaptive')]}
        aux_sets = [{engine[c]['target_id'] for c, _ in edges} for g, edges in groups.items() if GROUPS[g] == 8]
        require(all(s == aux_sets[0] for s in aux_sets) and aux_sets[0] <= full, 'Auxiliary subsets differ')
        require(all({engine[c]['target_id'] for c, _ in edges} == full for g, edges in groups.items() if GROUPS[g] == 24), 'Core populations differ')
    return engine, data, groups


def usage_interval(row: dict[str, Any], name: str) -> list[float]:
    if name == 'calls':
        return [row['usage']['calls']] * 2
    if name == 'total_tokens':
        return [row['usage']['input_tokens'][i] + row['usage']['output_tokens'][i] for i in range(2)]
    return row['usage'][name]


def compute(expected: dict[str, Any], rows: list[dict[str, Any]], *, bootstrap_reps: int = REPS,
            seed: int = SEED, strict_production: bool = True) -> dict[str, Any]:
    require(type(bootstrap_reps) is int and bootstrap_reps > 0 and type(seed) is int and seed >= 0, 'Invalid bootstrap settings')
    if strict_production:
        require(bootstrap_reps == REPS and seed == SEED, 'Production bootstrap requires 20000 draws and seed 20270901')
        require('target_metadata' in expected, 'Production project order requires target_metadata')
    engine, data, groups = validate(expected, rows, strict_production)
    derived = derived_pairs(engine, strict_production)
    output, derived_output = [], []
    for group, edges in sorted({**groups, **derived}.items()):
        modules: dict[str, Any] = {}
        for target in sorted({engine[c]['target_id'] for c, _ in edges}):
            pairs = sorted([(c, t) for c, t in edges if engine[c]['target_id'] == target], key=lambda p: engine[p[0]]['repeat'])
            module: dict[str, Any] = {'project': engine[pairs[0][0]]['project'], 'pairs': [
                {'repeat': engine[c]['repeat'], 'control_run_id': c, 'treatment_run_id': t} for c, t in pairs], 'metrics': {}, 'repeat_descriptives': {}}
            for metric in ('line', 'branch'):
                total = data[pairs[0][0]]['coverage'][metric]['total']
                module.setdefault('coverage_inventory', {})[metric] = {
                    'original_denominator': total,
                    'control_covered_by_repeat': [data[c]['coverage'][metric]['covered'] for c, _ in pairs],
                    'treatment_covered_by_repeat': [data[t]['coverage'][metric]['covered'] for _, t in pairs],
                    'control_valid_by_repeat': [data[c]['valid'] for c, _ in pairs],
                    'treatment_valid_by_repeat': [data[t]['valid'] for _, t in pairs]}
                # A structurally inapplicable metric stays NA even when a suite is invalid;
                # positive-universe invalid coverage propagates unresolved without filtering.
                valid = all(data[r]['valid'] for pair in pairs for r in pair)
                if total == 0 or not valid:
                    status = 'structural_na' if total == 0 else 'unresolved_invalid_coverage'
                    for label in ('control', 'treatment', 'difference'):
                        module['metrics'][metric + '.' + label] = estimate(None, status)
                    module['repeat_descriptives'][metric] = {'status': status, 'n': len(pairs)}
                else:
                    cvalues = [[data[c]['coverage'][metric]['covered'] / total] * 2 for c, _ in pairs]
                    tvalues = [[data[t]['coverage'][metric]['covered'] / total] * 2 for _, t in pairs]
                    cv, tv = [mean(v[i] for v in cvalues) for i in range(2)], [mean(v[i] for v in tvalues) for i in range(2)]
                    module['metrics'].update({metric + '.control': estimate(cv), metric + '.treatment': estimate(tv), metric + '.difference': difference(tv, cv)})
                    module['repeat_descriptives'][metric] = {'control': descriptive(cvalues), 'treatment': descriptive(tvalues), 'difference': descriptive([[t[0]-c[0]]*2 for c, t in zip(cvalues, tvalues, strict=True)])}
            for metric in USAGE:
                cvv, tvv = [usage_interval(data[c], metric) for c, _ in pairs], [usage_interval(data[t], metric) for _, t in pairs]
                cv, tv = summed(cvv), summed(tvv)
                module['metrics'].update({metric + '.control': estimate([v/len(pairs) for v in cv]), metric + '.treatment': estimate([v/len(pairs) for v in tv]), metric + '.difference': difference([v/len(pairs) for v in tv], [v/len(pairs) for v in cv]), metric + '.ratio_T_to_C': ratio(tv, cv)})
                module['repeat_descriptives'][metric] = {'control': descriptive(cvv), 'treatment': descriptive(tvv), 'difference': descriptive([difference(t, c)['interval'] for c, t in zip(cvv, tvv, strict=True)])}
            modules[target] = module
        # Match primary statistics_input: target_metadata insertion order, then
        # project first occurrence after restricting to this population. Never
        # sort project names or let random run execution order choose indices.
        target_order = expected.get('target_metadata', dict.fromkeys(p['target_id'] for p in engine.values()))
        require(set(modules) <= set(target_order), 'Missing target metadata for project order')
        projects = list(dict.fromkeys(modules[t]['project'] for t in target_order if t in modules))
        if 'target_metadata' in expected:
            require(all(expected['target_metadata'][t]['project'] == m['project'] for t, m in modules.items()), 'Target metadata project mismatch')
        auxiliary = group[0] not in ('core', 'prompt_only') and group not in DERIVED
        sequence = np.random.SeedSequence(seed, spawn_key=(1,) if auxiliary else ())
        rng = np.random.Generator(np.random.PCG64(sequence))
        draws = rng.integers(0, len(projects), size=(bootstrap_reps, len(projects)), dtype=np.int64)
        bootstrap_identity = {'generator': 'PCG64', 'seed': seed, 'draws': bootstrap_reps,
                              'spawn_key': list(sequence.spawn_key), 'project_order': projects,
                              'numpy_version': np.__version__,
                              'indices_sha256': sha256(draws.astype('<i8').tobytes()).hexdigest()}
        metrics = {}
        for name in next(iter(modules.values()))['metrics']:
            per_project = {p: combine([m['metrics'][name] for m in modules.values() if m['project'] == p]) for p in projects}
            metrics[name] = {'module_equal': combine([m['metrics'][name] for m in modules.values()]), 'project_equal': combine(list(per_project.values())), 'projects': per_project,
                             'module_status_counts': {s: sum(m['metrics'][name]['status'] == s for m in modules.values()) for s in sorted({m['metrics'][name]['status'] for m in modules.values()})},
                             'cluster_sensitivity': bootstrap(per_project, draws)}
        batch = {}
        for name in USAGE:
            cv, tv = summed([usage_interval(data[c], name) for c, _ in edges]), summed([usage_interval(data[t], name) for _, t in edges])
            batch[name] = {'control_sum': cv, 'treatment_sum': tv, 'difference_T_minus_C': difference(tv, cv), 'ratio_T_to_C': ratio(tv, cv)}
        record = {'analysis': group[0], 'control_label': group[1], 'treatment_label': group[2], 'direction': 'treatment minus control; ratio treatment/control', 'module_count': len(modules), 'project_count': len(projects), 'pair_count': len(edges), 'bootstrap': bootstrap_identity, 'modules': modules, 'metrics': metrics, 'batch_totals': batch}
        if group in DERIVED:
            record.update(contrast_id=group[0], provenance='derived_shared_existing_controls',
                          scope='Prospectively specified secondary contrast; no new runs, control edges, or primary test')
            derived_output.append(record)
        else:
            output.append(record)
    return {'schema_version': 1, 'scope': 'secondary pure arithmetic; verified normalized inputs required; no raw-proof attestation', 'engine_rows': len(rows), 'groups': output, 'derived_contrasts': derived_output,
            'bootstrap': {'generator': 'PCG64', 'seed': seed, 'repetitions': bootstrap_reps, 'cluster': 'whole project including all modules and repeats', 'undefined_draw_policy': 'count and retain; no quantiles if any draw undefined'},
            'weighting': 'repeat mean then applicable module mean within project then equal project; ratio uses repeat sums before module/project averaging; differences are fractions, not percentage points',
            'all_engine_usage': {name: summed([usage_interval(row, name) for row in rows]) for name in USAGE},
            'validity': {'valid': sum(row['valid'] for row in rows), 'invalid': sum(not row['valid'] for row in rows)}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected', type=Path, required=True)
    parser.add_argument('--rows', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = compute(json.loads(args.expected.read_text()), json.loads(args.rows.read_text()))
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')


if __name__ == '__main__':
    main()
