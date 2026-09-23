#!/usr/bin/env python3
"""Raw-backed formal primary coverage adapter, not the complete formal analysis bundle."""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any


def helper(name: str) -> Any:
    spec = importlib.util.spec_from_file_location('formal_analysis_'+name.replace('-', '_'),
                                                Path(__file__).with_name(name+'.py'))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


paired = helper('compare-paired-coverage')
legacy = paired.legacy
require, reference, digest, file_hash = legacy.require, legacy.reference, legacy.digest, legacy.file_hash
CAPS = {'usd': .15, 'calls': 12, 'tokens': 125000, 'wall_seconds': 1800}


ANALYSIS_SCRIPTS = ('analyze-formal-paired-coverage.py', 'compare-paired-coverage.py',
                    'compare-native-coverup.py', 'formal-paired-statistics.py',
                    'evaluate-adaptive-branch-gates.py', 'evaluate-branch-elimination-gates.py')


def verify_analysis_implementation(runtime: dict[str, Any], freeze: dict[str, Any]) -> None:
    from adaptive_testgen.generation import engine
    actual = engine.code_provenance()
    require(actual == runtime and actual['dirty'] is False,
            'Loaded analysis package differs from frozen runtime provenance')
    root = Path(engine.__file__).resolve().parents[3]
    require(Path(__file__).resolve().parent == root/'scripts',
            'Analyzer script and loaded package come from different runtimes')
    require(bool(actual['source_files']), 'Missing loaded package source inventory')
    paths = {str((root/name).resolve()): value for name, value in actual['source_files'].items()}
    for name in ANALYSIS_SCRIPTS:
        path = root/'scripts'/name
        paths[str(path.resolve())] = file_hash(path)
    for filename, expected in paths.items():
        require(freeze['files'].get(filename) == expected and file_hash(Path(filename)) == expected,
                'Analysis implementation absent or changed in freeze: '+filename)
    require(Path(paired.__file__).resolve() == root/'scripts/compare-paired-coverage.py' and
            Path(legacy.__file__).resolve() == root/'scripts/compare-native-coverup.py',
            'Loaded analysis helpers come from a different runtime')


def validate_preflight(proof: dict[str, Any], expected_ref: dict[str, Any], runtime: dict[str, Any]) -> None:
    require(proof.get('passed') is True and proof['expected_sha256'] == expected_ref['sha256'] and
            proof['runtime'] == runtime, 'Preflight not passed or differs from expected/runtime')


def primary_design(expected: dict[str, Any], proof: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    require(expected['identity_complete'] is True and len(expected['runs']) == 648 and
            expected['expected_run_count'] == 648 and expected['engine_run_count'] == 576 and
            expected['native_run_count'] == 72, 'Incomplete formal648 expected matrix')
    rows = {r['run_id']: r for r in expected['runs']}
    require(len(rows) == 648, 'Duplicate expected IDs')
    targets = expected['target_metadata']
    require(len(targets) == 24 and len({t['project'] for t in targets.values()}) == 12 and
            set(Counter(t['project'] for t in targets.values()).values()) == {2}, 'Wrong formal project population')
    core = {rid for rid, r in rows.items() if r['treatment'] == 'core-adaptive'}
    native = {rid for rid, r in rows.items() if r['runner_kind'] == 'native_coverup'}
    require(len(core) == len(native) == len(expected['native_pairs']) == 72, 'Wrong primary population')
    modules, pairs, seen = [], [], set()
    for tid, target in targets.items():
        modules.append({'module_id': target['project_root']+'::'+target['target_file'],
                        'project_root': target['project_root'], 'target_file': target['target_file'],
                        'universe_sha256': proof['module_universe_hashes'][tid]})
    for pair in expected['native_pairs']:
        tid, repeat = pair['target_id'], pair['repeat']
        require((tid, repeat) not in seen and tid in targets and repeat in (0, 1, 2), 'Wrong/duplicate primary pair')
        seen.add((tid, repeat))
        a, n = rows[pair['adaptive_run_id']], rows[pair['native_run_id']]
        require(a['run_id'] in core and n['run_id'] in native and
                a['target_id'] == n['target_id'] == tid and a['repeat'] == n['repeat'] == repeat,
                'Pair includes non-core Adaptive or mismatched native')
        target = targets[tid]
        pairs.append({'module_id': target['project_root']+'::'+target['target_file'], 'repeat': repeat,
                      'adaptive_run_id': a['run_id'], 'native_run_id': n['run_id']})
    require({p['adaptive_run_id'] for p in pairs} == core and {p['native_run_id'] for p in pairs} == native,
            'Missing primary IDs')
    return {'schema_version': 1, 'scope': 'formal', 'repeat_ids': [0, 1, 2], 'modules': modules, 'pairs': pairs,
            'empty_adaptive_policy': 'checkpoint_empty_inventory_zero_v1'}, rows


def formal_usage(ids: dict[str, str], ledger: dict[str, Any], audit_dir: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Formal caps are explicit; reuse raw parser/status checks, never monkeypatch legacy caps."""
    inventory, hashes = {}, {}
    for path in audit_dir.glob('*.json'):
        audit = legacy.read(path)
        if audit.get('run_id') not in ids:
            continue
        qid = audit['request_id']
        require(qid not in inventory and path.name == qid+'.json', 'Duplicate/misnamed audit')
        inventory[qid] = audit
        hashes[str(path.resolve())] = file_hash(path)
    selected = {q: r for q, r in ledger['requests'].items() if r['run_id'] in ids}
    require(set(inventory) == set(selected), 'Missing or extra selected request audit')
    require(set(ids) <= set(ledger['runs']), 'Missing ledger registrations')
    summaries: dict[str, dict[str, Any]] = {}
    for rid, arm in ids.items():
        require(ledger['runs'][rid]['limits'] == CAPS, 'Formal ledger caps differ')
        summaries[rid] = {'run_id': rid, 'arm': arm, 'calls': 0, 'input_tokens': 0, 'output_tokens': 0,
                          'cached_tokens': 0, 'known_usd': 0., 'unknown_reserved_usd': 0.,
                          'unknown_input_bound': 0, 'unknown_output_bound': 0, 'unknown_requests': []}
    for qid, record in selected.items():
        audit, rid = inventory[qid], record['run_id']
        require(audit['run_id'] == rid and audit['request_id'] == qid, 'Raw request identity differs')
        require(record['status'] != 'pending', 'Pending formal request')
        legacy.validate_request_account(audit, record)
        payload, row, prices = audit['request'], summaries[rid], ledger['prices']
        require(payload['model'] == 'gpt-6-luna' and payload['reasoning'] == {'effort': 'none'} and
                payload['max_output_tokens'] == 2048, 'Request model/output differs')
        require((payload.get('temperature') == 0 and 'top_p' not in payload) or
                (ids[rid] == 'adaptive' and payload.get('temperature') == .7 and payload.get('top_p') == .95),
                'Unexpected decoding')
        row['calls'] += 1
        usage = record.get('usage')
        if usage is None:
            ib, ob = len(json.dumps(payload, ensure_ascii=False).encode())+512, 2048
            cost = (ib*max(prices['input_per_million'], prices['cache_write_per_million'])+
                    ob*prices['output_per_million'])/1e6
            require(record['reserved_tokens'] == ib+ob and math.isclose(record['reserved_usd'], cost,
                    rel_tol=1e-12, abs_tol=1e-12), 'Unknown reservation differs from exact request')
            row['unknown_input_bound'] += ib
            row['unknown_output_bound'] += ob
            row['unknown_reserved_usd'] += cost
            row['unknown_requests'].append(qid)
        else:
            for k in ('input_tokens', 'output_tokens', 'cached_tokens'):
                row[k] += usage.get(k, 0)
            cached, writes = usage.get('cached_tokens', 0), usage.get('cache_write_tokens', 0)
            cost = ((usage['input_tokens']-cached-writes)*prices['input_per_million']+
                    cached*prices['cached_per_million']+writes*prices['cache_write_per_million']+
                    usage['output_tokens']*prices['output_per_million'])/1e6
            require(math.isfinite(record['actual_usd']) and math.isclose(record['actual_usd'], cost,
                    rel_tol=1e-12, abs_tol=1e-12), 'Actual request cost differs')
            row['known_usd'] += cost
    for row in summaries.values():
        row['cost_interval_usd'] = [row['known_usd'], row['known_usd']+row['unknown_reserved_usd']]
    return list(summaries.values()), hashes


def statistics_input(expected: dict[str, Any], core: dict[str, Any]) -> dict[str, Any]:
    require(core['evidence_status'] == 'complete' and core['adaptive_all_valid'] is True,
            'Unresolved/invalid adaptive cannot enter arithmetic kernel')
    targets = expected['target_metadata']
    by_module = {t['project_root']+'::'+t['target_file']: (tid, t) for tid, t in targets.items()}
    by_id = {r['run_id']: r for r in expected['runs']}
    auxiliary = {by_id[e['treatment_run_id']]['target_id'] for e in expected['controls'] if e['analysis'] == 'support'}
    require(len(auxiliary) == 8 and len({targets[t]['project'] for t in auxiliary}) == 8,
            'Wrong fixed auxiliary population')
    populations = {}
    for name, selected in [('main', set(targets)), ('auxiliary', auxiliary)]:
        projects: dict[str, list[dict[str, Any]]] = {}
        cells: list[dict[str, Any]] = []
        universes: dict[str, dict[str, int]] = {}
        for pair in core['pairs']:
            tid, target = by_module[pair['module_id']]
            if tid not in selected:
                continue
            den = {m: pair[m]['denominator'] for m in ('line', 'branch')}
            require(universes.setdefault(tid, den) == den, 'Cross-repeat universe changed')
            metrics: dict[str, Any] = {}
            for metric in ('line', 'branch'):
                value = pair[metric]
                if den[metric] == 0:
                    require(value['status'] == 'structural_na', 'Invalid structural NA')
                    metrics[metric] = None
                else:
                    require(value['status'] == 'bounded' and len(value['difference']) == 2, 'Missing positive denominator bounds')
                    metrics[metric] = {label: dict(zip(('numerator', 'denominator'), value['difference'][i]['fraction'], strict=True))
                                       for i, label in enumerate(('lower', 'upper'))}
            cells.append({'project_id': target['project'], 'module_id': tid, 'repeat': pair['repeat'], 'metrics': metrics})
        for tid in targets:
            if tid in selected:
                projects.setdefault(targets[tid]['project'], []).append({'module_id': tid, 'universes': universes[tid]})
        populations[name] = {'evidence_status': 'complete', 'all_adaptive_valid': True, 'repeat_ids': [0, 1, 2],
                             'projects': [{'project_id': p, 'modules': modules} for p, modules in projects.items()], 'cells': cells}
    return {'schema_version': 1, 'populations': populations}


def load(manifest: dict[str, Any], audit_dir: Path) -> tuple[Any, ...]:
    hashes = {}
    def bound(value: dict[str, str]) -> Any:
        result = reference(value)
        hashes[str(Path(value['path']).resolve())] = value['sha256']
        return result
    expected, launch, replay, seal = (bound(manifest[k]) for k in
                                     ('expected', 'launch_receipt', 'canonical_replay_receipt', 'seal'))
    freeze = bound(manifest['analysis_freeze'])
    legacy.verify_hashes(freeze['files'])
    legacy.verify_hashes(seal['files'])
    hashes.update(freeze['files'])
    hashes.update(seal['files'])
    require(seal['status'] == 'sealed' and launch['seal'] == manifest['seal'] and
            launch['expected'] == manifest['expected'], 'Wrong actual formal launch seal/matrix')
    launch_manifest = bound(seal['manifest'])
    require(launch['manifest'] == seal['manifest'] and launch_manifest['expected'] == manifest['expected'] and
            launch_manifest['canonical_ledger'] == launch['ledger'], 'Launch manifest binding differs')
    runtime = manifest['runtime']
    verify_analysis_implementation(runtime, freeze)
    require(launch['runtime'] == seal['runtime'] == replay['runtime'] == runtime and
            runtime['dirty'] is False and len(runtime['commit']) == 40, 'Runtime identity differs')
    require(replay['timeout'] == 30 and replay['stability_repeats'] == 2, 'Canonical replay policy differs')
    planned_tasks = [{'arm': 'native' if r['runner_kind'] == 'native_coverup' else 'adaptive', 'run_id': r['run_id']}
                     for r in expected['runs']]
    require(launch['ordered_tasks'] == planned_tasks, 'Actual formal launch matrix/order differs')
    proof = bound(launch['preflight'])
    validate_preflight(proof, manifest['expected'], runtime)
    legacy.verify_hashes(proof['evidence_hashes'])
    hashes.update(proof['evidence_hashes'])
    design, rows = primary_design(expected, proof)
    cells = manifest['cells']
    paired.validate_design_cells(design, cells)
    policy = manifest['comparison_policy']
    require(file_hash(Path(policy['path'])) == policy['sha256'], 'Comparison policy changed')
    hashes[str(Path(policy['path']).resolve())] = policy['sha256']
    branch = bound(manifest['adaptive_branch_gate'])
    legacy.verify_hashes(branch['provenance'])
    hashes.update(branch['provenance'])
    require(set(replay['results']) == {p['native_run_id'] for p in design['pairs']}, 'Missing native replay population')
    from adaptive_testgen.baselines.coverup import UPSTREAM_COMMIT
    from adaptive_testgen.evaluation.coverup_replay import inspect_native
    from adaptive_testgen.generation.engine import RunConfig, config_dict, project_hashes
    from adaptive_testgen.runtime.formal import environment_fingerprint
    adaptive, native, environments, projects = {}, {}, {}, {}
    for cell in cells:
        arid, nrid = cell['adaptive_run_id'], cell['native_run_id']
        ac, nc = rows[arid]['config'], rows[nrid]['config']
        require(config_dict(RunConfig(**ac)) == ac and digest(ac)[:24] == arid, 'Canonical adaptive identity differs')
        require({k: ac[v] for k, v in [('usd', 'max_usd'), ('calls', 'max_calls'), ('tokens', 'max_tokens'),
                                    ('wall_seconds', 'wall_seconds')]} == CAPS and
                {k: nc[v] for k, v in [('usd', 'max_usd'), ('calls', 'max_calls'), ('tokens', 'max_tokens'),
                                    ('wall_seconds', 'timeout')]} == CAPS, 'Formal per-run caps differ')
        require(Path(cell['adaptive_result']['path']).resolve() ==
                (Path(launch_manifest['adaptive_output_root'])/arid/'result.json').resolve() and
                Path(cell['native_artifact']).resolve() ==
                (Path(launch_manifest['native_output_root'])/nrid/'adaptation-result.json').resolve(),
                'Endpoint path differs from actual formal launch outputs')
        require(nc['passes'] == 3 and nc['max_concurrency'] == 1 and ac['timeout'] == 30 and
                ac['stability_repeats'] == 2, 'Native algorithm/canonical stability policy differs')
        a = bound(cell['adaptive_result'])
        require(a['run_id'] == arid and a['config'] == ac and a['fingerprints']['generator'] == runtime and
                a['fingerprints']['config'] == digest(ac), 'Wrong adaptive endpoint')
        paired.attach_empty_inventory_proof(design, cell, a, hashes)
        checkpoint_ref = dict(path=str(Path(cell['adaptive_result']['path']).parent/'checkpoint.json'))
        checkpoint_ref['sha256'] = file_hash(Path(checkpoint_ref['path']))
        checkpoint = bound(checkpoint_ref)
        require(checkpoint['sha256'] == digest(checkpoint['state']) and checkpoint['state']['result'] == a,
                'Adaptive checkpoint/result mismatch')
        artifact = Path(cell['native_artifact'])
        inspected = inspect_native(artifact)
        raw = inspected['native']
        require(raw['config'] == nc and raw['run_id'] == nrid and raw['source_hashes'] == rows[nrid]['native_project_files']
                and raw['upstream_commit'] == UPSTREAM_COMMIT, 'Native artifact differs from formal identity')
        require(nrid == 'coverup-'+digest({'config': nc, 'source': raw['source_hashes'], 'upstream': UPSTREAM_COMMIT})[:24],
                'Native run ID changed')
        require(Path(replay['results'][nrid]['path']).resolve() == Path(cell['native_replay_result']).resolve(),
                'Replay path differs')
        n = bound(replay['results'][nrid])
        ep = n['evaluation_provenance']
        require(n['run_id'] == nrid and n['native_generation'] == raw and n['baseline_kind'] == 'coverup_native' and
                n['measurement_schema'] == 'canonical-source-v2' and ep['generator'] == runtime and
                ep['api_calls'] == ep['ledger_writes'] == 0 and ep['original_artifacts'] == inspected['artifacts'],
                'Native canonical provenance differs')
        for value in inspected['artifacts'].values():
            require(file_hash(Path(value['path'])) == value['sha256'], 'Native artifact bytes changed')
            hashes[str(Path(value['path']).resolve())] = value['sha256']
        root, python = ac['project_root'], ac['python']
        require(nc['project_root'] == cell['project_root'] == root and nc['module_files'] == [cell['target_file']]
                and ac['target_file'] == cell['target_file'] and ac['qualname'] is None and
                n['config']['qualname'] is None and n['config']['python'] == python, 'Canonical scope/python differs')
        if root not in projects:
            projects[root] = project_hashes(Path(root))
        for interpreter in (python, nc['python']):
            if interpreter not in environments:
                environments[interpreter] = environment_fingerprint(interpreter)
        require(a['fingerprints']['project'] == n['fingerprints']['project'] == projects[root] == proof['projects'][root],
                'Original canonical source changed')
        require(a['fingerprints']['environment'] == n['fingerprints']['environment'] == environments[python] ==
                cell['canonical_environment_fingerprint'] == proof['environments'][python], 'Canonical environment differs')
        require(launch['native_environments'][nc['python']] == environments[nc['python']] == proof['native_environments'][nc['python']],
                'Native environment differs')
        require(file_hash(Path(root)/cell['target_file']) == cell['source_sha256'], 'Target bytes changed')
        for result in (a, n):
            legacy.validate_endpoint(result)
            require(result['coverage']['universe'] == result['initial_coverage']['universe'], 'Coverage universe drift')
        adaptive[arid], native[nrid] = a, n
    ledger = bound(manifest['ledger_snapshot'])
    canonical = legacy.read(Path(launch['ledger']))
    require(all(canonical[k] == ledger[k] for k in ('prices', 'limits', 'signature')), 'Canonical campaign differs')
    ids = dict.fromkeys(adaptive, 'adaptive') | dict.fromkeys(native, 'native')
    require({q: r for q, r in ledger['requests'].items() if r['run_id'] in ids} ==
            {q: r for q, r in canonical['requests'].items() if r['run_id'] in ids}, 'Selected ledger requests changed')
    usage, raw_hashes = formal_usage(ids, ledger, audit_dir)
    hashes.update(raw_hashes)
    return expected, design, cells, adaptive, native, branch, usage, hashes


def analyze_validated(expected: dict[str, Any], design: dict[str, Any], cells: list[dict[str, Any]],
                      adaptive: dict[str, Any], native: dict[str, Any], branch: dict[str, Any]) -> tuple[Any, Any]:
    from adaptive_testgen.evaluation.paired_bounds import evaluate_bounds
    core = evaluate_bounds(design, cells, adaptive, native, branch)
    statistics = None
    if core['evidence_status'] == 'complete' and core['adaptive_all_valid']:
        statistics = helper('formal-paired-statistics').summarize(statistics_input(expected, core), production=True)
    return core, statistics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--audit-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), 'Refuse output overwrite')
    manifest = legacy.read(args.manifest)
    expected, design, cells, adaptive, native, branch, usage, hashes = load(manifest, args.audit_dir)
    original_aux = reference(manifest['original_auxiliary_selection'])
    require(expected['provenance'].get(str(Path(manifest['original_auxiliary_selection']['path']).resolve())) ==
            manifest['original_auxiliary_selection']['sha256'], 'Auxiliary selection not bound to original matrix')
    by_id = {r['run_id']: r for r in expected['runs']}
    require({by_id[e['treatment_run_id']]['target_id'] for e in expected['controls'] if e['analysis'] == 'support'} ==
            {m['target_id'] for m in original_aux['modules']}, 'Auxiliary controls changed fixed original subset')
    hashes[str(Path(manifest['original_auxiliary_selection']['path']).resolve())] = manifest['original_auxiliary_selection']['sha256']
    # Re-run the existing raw-backed mechanism checker; never trust a passed flag alone.
    inputs = {k: reference(v) for k, v in manifest['branch_inputs'].items() if k != 'results_root'}
    plans = {digest(c)[:24] for c in inputs['protocol']['runs']}
    require(plans == set(adaptive), 'Mechanism protocol is not core Adaptive72')
    for key in ('design', 'protocol', 'decomposition'):
        value = manifest['branch_inputs'][key]
        hashes[str(Path(value['path']).resolve())] = value['sha256']
    with tempfile.TemporaryDirectory(prefix='formal-branch-check-') as folder:
        destination = Path(folder)/'gate.json'
        subprocess.run([sys.executable, str(Path(__file__).with_name('evaluate-adaptive-branch-gates.py')),
            '--design', manifest['branch_inputs']['design']['path'], '--protocol', manifest['branch_inputs']['protocol']['path'],
            '--decomposition', manifest['branch_inputs']['decomposition']['path'], '--results', manifest['branch_inputs']['results_root'],
            '--ledger', manifest['ledger_snapshot']['path'], '--audit-dir', str(args.audit_dir), '--output', str(destination)],
            env=dict(os.environ), check=True)
        require(legacy.read(destination) == branch, 'Raw mechanism recomputation differs')
    core, statistics = analyze_validated(expected, design, cells, adaptive, native, branch)
    output = {'schema_version': 1, 'scope': 'formal_primary_component_not_complete_analysis_bundle',
              'paired_module_diagnostics': core, 'project_equal_statistics': statistics, 'usage': usage,
              'primary_arithmetic_direction': statistics['populations']['main']['arithmetic_direction'] if statistics else 'unresolved',
              'warning': 'Module-equal paired decision is diagnostic; primary weights are project-equal. Auxiliary output here is native coverage sensitivity, not all auxiliary studies.',
              'provenance': hashes | {str(args.manifest.resolve()): file_hash(args.manifest),
                                     str(Path(__file__).resolve()): file_hash(Path(__file__))}}
    legacy.verify_hashes(output['provenance'])
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output/'primary-coverage.json').open('x') as stream:
        json.dump(output, stream, indent=2, allow_nan=False)
        stream.write('\n')


if __name__ == '__main__':
    main()
