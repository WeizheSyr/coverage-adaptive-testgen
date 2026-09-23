#!/usr/bin/env python3
"""Build guarded formal paired identities; never generate tests or call a model."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from typing import Any

from adaptive_testgen.baselines.coverup import UPSTREAM_COMMIT, CoverUpConfig
from adaptive_testgen.generation.engine import RunConfig, config_dict, project_hashes
from adaptive_testgen.schema import stable_hash


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def sha(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def validate_controls(rows: list[dict[str, Any]], controls: list[dict[str, Any]]) -> None:
    by_id = {r['run_id']: r for r in rows}
    require(len(by_id) == len(rows), 'Duplicate run identities')
    allowed = {'history': {'history'}, 'support': {'support_policy'}, 'dependency': {'dependencies'},
               'prompt_only': {'source_presentation'}, 'core': {'strategy'},
               'static_slice': {'strategy'}, 'llmlingua2': {'strategy', 'compression', 'compression_runtime'}}
    for edge in controls:
        left, right = by_id[edge['control_run_id']], by_id[edge['treatment_run_id']]
        require(all(left[k] == right[k] for k in ('target_id', 'project', 'repeat')), 'Control cell differs')
        a, b = asdict(RunConfig(**left['config'])), asdict(RunConfig(**right['config']))
        differences = {key for key in a if a[key] != b[key]}
        require(differences == allowed[edge['analysis']], 'Non-isolated control: '+edge['analysis'])
        if edge['analysis'] == 'history':
            require(a['criterion_policy'] == b['criterion_policy'] == 'all_remaining' and
                    a['history'] == 'reset' and b['history'] == 'retain', 'History control is not dedicated reset')
        if edge['analysis'] == 'prompt_only':
            require(a['source_presentation'] == 'reconstruct' and b['source_presentation'] == 'prompt_only',
                    'Wrong source presentation comparison')


def build(old: dict[str, Any], auxiliary: dict[str, Any], *, label: str,
          native_mapping: dict[str, Any] | None = None, engine_only: bool = False) -> dict[str, Any]:
    require(isinstance(label, str) and bool(label.strip()), 'New budget label required')
    targets = old['target_metadata']
    require(len(targets) == 24 and set(Counter(t['project'] for t in targets.values()).values()) == {2},
            'Original fixed 24 modules / two per project required')
    require(len({t['project'] for t in targets.values()}) == 12, 'Original twelve projects required')
    auxiliary_ids = [m['target_id'] for m in auxiliary['modules']]
    require(len(auxiliary_ids) == len(set(auxiliary_ids)) == 8 and set(auxiliary_ids) <= set(targets) and
            len({targets[t]['project'] for t in auxiliary_ids}) == 8 and
            Counter(targets[t]['suite'] for t in auxiliary_ids) == {'CM': 4, 'PY': 4}, 'Fixed auxiliary subset invalid')
    require(engine_only == (native_mapping is None), 'Supply complete native mapping or explicit engine-only')
    if native_mapping is not None:
        require(set(native_mapping) == set(targets), 'Native mapping must cover exactly all 24 target IDs')
    templates = {(r['target_id'], r['repeat'], r['treatment']): r for r in old['runs']}
    require(len(templates) == len(old['runs']) == 480, 'Original expected matrix differs')
    require(label not in {r['config'].get('budget_label') for r in old['runs']}, 'Do not reuse old budget label')
    rows: list[dict[str, Any]] = []
    controls: list[dict[str, Any]] = []
    core = {}
    source_inventory = {}
    native_requirements = []
    for tid, target in targets.items():
        root = Path(target['project_root'])
        require(sha(root/target['target_file']) == target['source_sha256'], 'Original source changed: '+tid)
        require(Path(target['python']).is_file(), 'Canonical interpreter missing: '+tid)
        source_inventory[tid] = project_hashes(root)

    def add(tid: str, repeat: int, treatment: str, **changes: Any) -> str:
        base = templates[tid, repeat, 'core-adaptive']
        values = dict(base['config'], budget_label=label, criterion_policy='branch_focus', history='reset',
                      format_repair_policy='compact_on_truncation')
        values.update(changes)
        config = RunConfig(**values)
        config.validate()
        require(config.python == targets[tid]['python'] and config.max_calls == 12 and config.max_tokens == 125000
                and config.max_usd == .15 and config.wall_seconds == 1800, 'Canonical environment/budgets changed')
        values = config_dict(config)
        rid = stable_hash(values)[:24]
        rows.append({**{k: base[k] for k in ('target_id', 'project', 'suite', 'stratum', 'repeat')},
                     'run_id': rid, 'runner_kind': 'engine', 'treatment': treatment, 'config': values})
        return rid

    def edge(kind: str, control: str, treatment: str) -> None:
        controls.append({'analysis': kind, 'control_run_id': control, 'treatment_run_id': treatment})

    for tid in targets:
        for repeat in range(3):
            for strategy in ('full', 'cfg', 'legacy_backward', 'adaptive'):
                core[tid, repeat, strategy] = add(tid, repeat, 'core-'+strategy, strategy=strategy)
            for strategy in ('cfg', 'legacy_backward', 'adaptive'):
                edge('core', core[tid, repeat, 'full'], core[tid, repeat, strategy])
            prompt = add(tid, repeat, 'prompt_only', source_presentation='prompt_only')
            edge('prompt_only', core[tid, repeat, 'adaptive'], prompt)
    for tid in auxiliary_ids:
        for repeat in range(3):
            for strategy in ('full', 'adaptive'):
                reset = add(tid, repeat, 'history-'+strategy+'-reset', strategy=strategy,
                            criterion_policy='all_remaining')
                retain = add(tid, repeat, 'history-'+strategy+'-retain', strategy=strategy,
                             criterion_policy='all_remaining', history='retain')
                edge('history', reset, retain)
            control = core[tid, repeat, 'adaptive']
            edge('support', control, add(tid, repeat, 'adaptive-native-support', support_policy='native'))
            for dependency in ('demand', 'hybrid'):
                edge('dependency', control, add(tid, repeat, 'adaptive-'+dependency, dependencies=dependency))
            edge('static_slice', control, add(tid, repeat, 'static_slice', strategy='dependency'))
            compressor = templates[tid, repeat, 'llmlingua2']['config']
            edge('llmlingua2', control, add(tid, repeat, 'llmlingua2', strategy='llmlingua2',
                 compression=compressor['compression'], compression_runtime=compressor['compression_runtime']))
    require(len(rows) == 576, 'Engine population mismatch')
    validate_controls(rows, controls)
    native_pairs = []
    native_sources = {}
    for tid, target in targets.items():
        root = Path(target['project_root'])
        if engine_only:
            native_requirements.append({'target_id': tid, 'project_root': str(root),
                'target_file': target['target_file'], 'required_mapping_keys': ['python', 'source_dir', 'source_receipt'],
                'repeats': [0, 1, 2], 'identity_status': 'not_constructed_no_native_run_ids'})
            continue
        assert native_mapping is not None
        mapping = native_mapping[tid]
        require(isinstance(mapping, dict) and set(mapping) == {'python', 'source_dir', 'source_receipt'} and
                all(isinstance(v, str) and Path(v).is_absolute() for v in mapping.values()),
                'Native mapping requires explicit absolute string paths: '+tid)
        require(Path(mapping['python']).is_file() and Path(mapping['source_receipt']).is_file() and
                Path(mapping['source_dir']).is_dir(), 'Native environment/source receipt missing: '+tid)
        require((root/target['target_file']).resolve().is_relative_to(Path(mapping['source_dir']).resolve()),
                'Native source directory does not contain target: '+tid)
        receipt = json.loads(Path(mapping['source_receipt']).read_text())
        require(receipt.get('commit') == UPSTREAM_COMMIT,
                'Native source receipt must identify official upstream')
        hashes = {str(p.relative_to(root)): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
        native_sources[tid] = hashes
        for repeat in range(3):
            config = CoverUpConfig(project_root=str(root), source_dir=mapping['source_dir'], python=mapping['python'],
                module_files=(target['target_file'],), source_receipt=mapping['source_receipt'], repeat=repeat,
                passes=3, timeout=1800, max_concurrency=1, max_calls=12, max_tokens=125000, max_usd=.15)
            config.validate()
            values = json.loads(json.dumps(asdict(config)))
            rid = 'coverup-'+stable_hash({'config': values, 'source': hashes, 'upstream': UPSTREAM_COMMIT})[:24]
            base = templates[tid, repeat, 'core-adaptive']
            rows.append({**{k: base[k] for k in ('target_id', 'project', 'suite', 'stratum', 'repeat')},
                         'run_id': rid, 'runner_kind': 'native_coverup', 'treatment': 'native_coverup',
                         'config': values, 'native_project_files': hashes})
            native_pairs.append({'target_id': tid, 'repeat': repeat,
                                 'adaptive_run_id': core[tid, repeat, 'adaptive'], 'native_run_id': rid})
    require(len({r['run_id'] for r in rows}) == len(rows), 'Duplicate final IDs')
    require(not {r['run_id'] for r in rows} & {r['run_id'] for r in old['runs']}, 'Old IDs reused')
    rows.sort(key=lambda r: (stable_hash([label, r['target_id'], r['repeat']]),
                             stable_hash([label, r['target_id'], r['repeat'], r['treatment']])))
    return {'schema_version': 1, 'dry_run_only': True, 'scope': 'formal_guarded_preparation',
            'runtime_freeze': 'PENDING', 'preflight': 'PENDING', 'identity_complete': not engine_only,
            'planned_total': 648, 'expected_run_count': len(rows), 'engine_run_count': 576,
            'native_run_count': len(native_pairs), 'budget_label': label,
            'sum_call_ceilings': sum(r['config']['max_calls'] for r in rows),
            'sum_token_ceilings': sum(r['config']['max_tokens'] for r in rows),
            'sum_usd_ceilings': round(sum(r['config']['max_usd'] for r in rows), 2),
            'runs': rows, 'controls': controls, 'native_pairs': native_pairs,
            'target_metadata': targets, 'source_inventory': source_inventory,
            'native_requirements': native_requirements,
            'readiness': 'Identity construction only; no runtime/source/environment/universe preflight attestation'}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, default=Path('configs/formal-candidate-v6/expected.json'))
    parser.add_argument('--auxiliary', type=Path, default=Path('configs/formal-candidate-v6/auxiliary-selection.json'))
    parser.add_argument('--native-environments', type=Path)
    parser.add_argument('--engine-only', action='store_true')
    parser.add_argument('--budget-label', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), 'Refuse output overwrite')
    paths = [args.original, args.auxiliary] + ([args.native_environments] if args.native_environments else [])
    hashes = {str(p.resolve()): sha(p) for p in paths}
    result = build(json.loads(args.original.read_text()), json.loads(args.auxiliary.read_text()),
                   label=args.budget_label, engine_only=args.engine_only,
                   native_mapping=json.loads(args.native_environments.read_text()) if args.native_environments else None)
    require(all(sha(Path(p)) == h for p, h in hashes.items()), 'Planning input changed')
    result['provenance'] = hashes | {str(Path(__file__).resolve()): sha(Path(__file__))}
    args.output.mkdir(parents=True, exist_ok=False)
    files = {'expected.json': result, 'engine.json': {'dry_run_only': True,
                'runs': [r['config'] for r in result['runs'] if r['runner_kind'] == 'engine']},
             'native-coverup.json': {'dry_run_only': True, 'identity_complete': result['identity_complete'],
                'configs': [r['config'] for r in result['runs'] if r['runner_kind'] == 'native_coverup'],
                'requirements': result['native_requirements']}}
    for name, payload in files.items():
        with (args.output/name).open('x') as stream:
            json.dump(payload, stream, indent=2)
            stream.write('\n')
    print(json.dumps({k: result[k] for k in ('identity_complete', 'expected_run_count', 'engine_run_count', 'native_run_count')}))


if __name__ == '__main__':
    main()
