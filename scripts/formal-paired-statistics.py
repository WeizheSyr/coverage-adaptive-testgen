#!/usr/bin/env python3
"""Arithmetic over already-validated fixed paired bounds; never a raw-evidence gate."""
from __future__ import annotations

import argparse
import json
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from typing import Any

import numpy as np

METRICS = ('line', 'branch')
SEED = 20270901
DRAWS = 20000


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def rational(value: Any) -> Fraction:
    require(isinstance(value, dict) and set(value) == {'numerator', 'denominator'}, 'Malformed rational')
    n, d = value['numerator'], value['denominator']
    require(type(n) is int and type(d) is int and d > 0, 'Rational requires integer numerator/positive denominator')
    result = Fraction(n, d)
    require(-1 <= result <= 1, 'Coverage difference outside [-1,1]')
    return result


def fraction(value: Fraction) -> dict[str, int]:
    return {'numerator': value.numerator, 'denominator': value.denominator}


def average(values: list[Fraction]) -> Fraction:
    return sum(values, Fraction()) / len(values)


def packed(values: tuple[Fraction, ...] | None) -> dict[str, Any]:
    if values is None:
        return {'status': 'structural_na', 'lower': None, 'upper': None,
                'lower_pp': None, 'upper_pp': None, 'arithmetic_direction': 'undefined'}
    low, high = values
    return {'status': 'bounded', 'lower': fraction(low), 'upper': fraction(high),
            'lower_pp': float(low * 100), 'upper_pp': float(high * 100),
            'arithmetic_direction': 'strictly_positive_lower' if low > 0 else 'not_strictly_positive_lower'}


def summarize_population(population: dict[str, Any], *, draws: int, seed: int,
                         stream: int = 0) -> dict[str, Any]:
    require(population.get('evidence_status') == 'complete' and
            population.get('all_adaptive_valid') is True,
            'Complete upstream evidence and all valid adaptive endpoints must be declared')
    require(type(draws) is int and draws > 0 and type(seed) is int and seed >= 0,
            'Invalid bootstrap settings')
    repeats = population['repeat_ids']
    require(bool(repeats) and all(type(r) is int and r >= 0 for r in repeats) and
            len(set(repeats)) == len(repeats), 'Invalid repeats')
    projects = population['projects']
    require(bool(projects), 'Empty population')
    names = [p['project_id'] for p in projects]
    require(all(isinstance(p, str) and p for p in names) and len(set(names)) == len(names),
            'Invalid/duplicate project IDs')
    universes = {}
    for project in projects:
        require(bool(project['modules']), 'Empty project')
        for module in project['modules']:
            key = (project['project_id'], module['module_id'])
            require(isinstance(key[1], str) and bool(key[1]) and key not in universes,
                    'Invalid/duplicate module')
            universe = module['universes']
            require(set(universe) == set(METRICS) and all(type(v) is int and v >= 0 for v in universe.values()),
                    'Invalid original universe')
            universes[key] = universe
    cells: dict[tuple[str, str, int], dict[str, Any]] = {}
    for cell in population['cells']:
        cell_key = (cell['project_id'], cell['module_id'], cell['repeat'])
        require(type(cell['repeat']) is int and cell_key not in cells, 'Duplicate/invalid cell')
        require(cell_key[:2] in universes and cell_key[2] in repeats, 'Unexpected cell')
        require(set(cell['metrics']) == set(METRICS), 'Missing metric')
        metrics: dict[str, Any] = {}
        for metric in METRICS:
            value = cell['metrics'][metric]
            if universes[cell_key[:2]][metric] == 0:
                require(value is None, 'Zero original universe requires structural NA')
                metrics[metric] = None
            else:
                require(isinstance(value, dict) and set(value) == {'lower', 'upper'},
                        'Positive universe cannot omit or filter invalid evidence')
                low, high = rational(value['lower']), rational(value['upper'])
                require(low <= high, 'Reversed coverage bounds')
                metrics[metric] = (low, high)
        cells[cell_key] = metrics
    expected = {(p, m, r) for p, m in universes for r in repeats}
    require(set(cells) == expected, 'Incomplete fixed cell matrix')
    module_values: dict[tuple[str, str], dict[str, Any]] = {}
    modules = []
    for key, universe in universes.items():
        values: dict[str, Any] = {}
        for metric in METRICS:
            values[metric] = (tuple(average([cells[(*key, r)][metric][i] for r in repeats])
                                    for i in (0, 1)) if universe[metric] else None)
        module_values[key] = values
        modules.append({'project_id': key[0], 'module_id': key[1], 'universes': universe,
                        'metrics': {m: packed(values[m]) for m in METRICS}})
    project_values = []
    project_rows = []
    for name in names:
        values = {}
        for metric in METRICS:
            applicable = [v[metric] for (p, _), v in module_values.items() if p == name and v[metric] is not None]
            values[metric] = tuple(average([v[i] for v in applicable]) for i in (0, 1)) if applicable else None
        project_values.append(values)
        project_rows.append({'project_id': name, 'metrics': {m: packed(values[m]) for m in METRICS}})
    sequence = np.random.SeedSequence(seed, spawn_key=() if stream == 0 else (stream,))
    indices = np.random.Generator(np.random.PCG64(sequence)).integers(
        0, len(names), size=(draws, len(names)), dtype=np.int64)
    primary, sensitivity, boot = {}, {}, {}
    for metric in METRICS:
        applicable_projects = [v[metric] for v in project_values if v[metric] is not None]
        applicable_modules = [v[metric] for v in module_values.values() if v[metric] is not None]
        primary[metric] = packed(tuple(average([v[i] for v in applicable_projects]) for i in (0, 1))
                                 if applicable_projects else None)
        sensitivity[metric] = packed(tuple(average([v[i] for v in applicable_modules]) for i in (0, 1))
                                     if applicable_modules else None)
        primary[metric]['applicable_project_ids'] = [n for n, v in zip(names, project_values, strict=True)
                                                     if v[metric] is not None]
        sensitivity[metric]['applicable_module_ids'] = [list(k) for k, v in module_values.items()
                                                       if v[metric] is not None]
        bounds = np.array([[float(v[metric][i]) if v[metric] is not None else np.nan for i in (0, 1)]
                           for v in project_values])
        samples = bounds[indices]
        counts = np.isfinite(samples[:, :, 0]).sum(axis=1)
        means = np.divide(np.nansum(samples, axis=1), counts[:, None],
                          out=np.full((draws, 2), np.nan), where=counts[:, None] > 0)
        undefined = int((counts == 0).sum())
        record: dict[str, Any] = {'undefined_draws': undefined, 'defined_draws': draws - undefined,
                                 'status': 'complete_draws' if not undefined else 'contains_undefined_draws'}
        for i, label in enumerate(('lower', 'upper')):
            record[label] = {'distribution': [float(x) if np.isfinite(x) else None for x in means[:, i]],
                             'percentile_95_interval': None if undefined else
                             [float(x) for x in np.quantile(means[:, i], [.025, .975], method='linear')]}
        boot[metric] = record
    return {'project_count': len(projects), 'module_count': len(modules), 'cell_count': len(cells),
            'repeat_ids': repeats, 'projects': project_rows, 'modules': modules,
            'project_equal_primary': primary, 'module_equal_sensitivity': sensitivity,
            'arithmetic_direction': 'both_strictly_positive_lower' if all(
                primary[m]['arithmetic_direction'] == 'strictly_positive_lower' for m in METRICS)
                else 'not_both_strictly_positive_lower',
            'bootstrap': {'purpose': 'composition_heterogeneity_sensitivity_not_population_inference',
                          'draws': draws, 'seed': seed, 'spawn_key': list(sequence.spawn_key),
                          'generator': 'PCG64', 'numpy_version': np.__version__,
                          'percentile_method': 'linear', 'project_order': names,
                          'indices_shape': list(indices.shape),
                          'indices_sha256': sha256(indices.astype('<i8').tobytes()).hexdigest(),
                          'metrics': boot}}


def summarize(data: dict[str, Any], *, draws: int = DRAWS, seed: int = SEED,
              production: bool = False) -> dict[str, Any]:
    require(data.get('schema_version') == 1 and set(data['populations']) == {'main', 'auxiliary'},
            'Require declared main and independent auxiliary populations')
    if production:
        require(draws == DRAWS and seed == SEED, 'Production bootstrap settings are fixed')
        for key, count, per_project in [('main', 12, 2), ('auxiliary', 8, 1)]:
            population = data['populations'][key]
            require(population['repeat_ids'] == [0, 1, 2] and len(population['projects']) == count and
                    all(len(p['modules']) == per_project for p in population['projects']),
                    'Wrong fixed production scope: '+key)
    return {'schema_version': 1,
            'scope': 'arithmetic_only_already_validated_finite_benchmark',
            'evidence_limit': 'Input flags are caller declarations, not evidence verification. Upstream raw validation, '
                              'all adaptive validity and approved native-skip bounds remain mandatory.',
            'bound_semantics': 'Deterministic endpoint bounds, not confidence intervals. Bootstrap lower and upper '
                               'distributions describe project composition sensitivity separately.',
            'populations': {key: summarize_population(data['populations'][key], draws=draws, seed=seed, stream=i)
                            for i, key in enumerate(('main', 'auxiliary'))}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), 'Refuse output overwrite')
    raw = args.input.read_bytes()
    result = summarize(json.loads(raw), production=True)
    require(args.input.read_bytes() == raw, 'Input changed during arithmetic')
    result['input'] = {'path': str(args.input.resolve()), 'sha256': sha256(raw).hexdigest()}
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')


if __name__ == '__main__':
    main()
