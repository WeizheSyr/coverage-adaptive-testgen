#!/usr/bin/env python3
"""Hash-bound prospective paired coverage analysis with declared historical-native reuse."""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
from pathlib import Path
from typing import Any


def load_legacy() -> Any:
    path = Path(__file__).resolve().with_name('compare-native-coverup.py')
    spec = importlib.util.spec_from_file_location('paired_native_evidence_helpers', path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


legacy = load_legacy()
require, reference, read = legacy.require, legacy.reference, legacy.read
digest, file_hash, verify_hashes = legacy.digest, legacy.file_hash, legacy.verify_hashes
validate_caps = legacy.validate_caps


def validate_design_cells(design: dict[str, Any], cells: list[dict[str, Any]]) -> None:
    keys = ('module_id', 'repeat', 'adaptive_run_id', 'native_run_id')
    actual = [{k: cell[k] for k in keys} for cell in cells]
    require(len(actual) == len(design['pairs']) and
            sorted(actual, key=digest) == sorted(design['pairs'], key=digest),
            'Cells differ from prospectively declared exact pairs')
    modules = {m['module_id']: m for m in design['modules']}
    require(len(modules) == len(design['modules']), 'Duplicate declared module')
    repeats = design['repeat_ids']
    require(repeats and len(set(repeats)) == len(repeats), 'Invalid declared repeats')
    require(len(cells) == len(modules)*len(repeats), 'Incomplete fixed population')
    require(len({(c['module_id'], c['repeat']) for c in cells}) == len(cells), 'Duplicate cell')
    for cell in cells:
        module = modules[cell['module_id']]
        require(cell['repeat'] in repeats and
                cell['module_id'] == cell['project_root']+'::'+cell['target_file'] and
                all(cell[k] == module[k] for k in ('project_root', 'target_file')),
                'Cell source or repeat differs from design')


def attach_empty_inventory_proof(design: dict[str, Any], cell: dict[str, Any],
                                 result: dict[str, Any], hashes: dict[str, str]) -> None:
    """Bind actual empty-suite state; never manufacture execution evidence."""
    if not (result.get('valid') is True and result.get('accepted_count') == 0
            and result.get('final_execution') is None):
        return
    if design.get('empty_adaptive_policy') != 'checkpoint_empty_inventory_zero_v1':
        return
    path = Path(cell['adaptive_result']['path']).resolve().with_name('checkpoint.json')
    envelope = read(path)
    state = envelope['state']
    require(envelope.get('sha256') == digest(state), 'Empty checkpoint checksum mismatch')
    require(state.get('run_id') == result['run_id'] == cell['adaptive_run_id']
            and state.get('result') == result and state.get('config') == result['config']
            and state.get('fingerprints') == result['fingerprints'],
            'Empty checkpoint result/config/fingerprint mismatch')
    require(state.get('suite') == {} and not result['config'].get('initial_tests')
            and state.get('candidates') == result['candidates']
            and not any(c.get('accepted') for c in result['candidates']),
            'Empty checkpoint contains admitted tests')
    require(result['coverage'] == result['initial_coverage'] == state.get('coverage')
            == state.get('initial_coverage') and result['coverage']['covered'] == [],
            'Empty checkpoint coverage is not original zero')
    proof = {'path': str(path), 'sha256': file_hash(path)}
    hashes[str(path)] = proof['sha256']
    cell['adaptive_empty_inventory_proof'] = {
        'policy': 'checkpoint_empty_inventory_zero_v1', 'checkpoint': proof, 'envelope': envelope}


def validate_prospective_bindings(manifest: dict[str, Any], design: dict[str, Any],
                                   protocol: dict[str, Any]) -> None:
    require(protocol.get('dry_run_only') is False, 'Candidate protocol remains guarded')
    for name in ('design', 'comparison_policy', 'native_protocol'):
        require(protocol.get(name) == manifest[name], 'Candidate protocol does not bind '+name)
    if design.get('mode') == 'fresh_paired_validation':
        from adaptive_testgen.generation.engine import RunConfig, config_dict
        ids = [digest(config_dict(RunConfig(**c)))[:24] for c in protocol['runs']]
        require(len(ids) == len(set(ids)) and all(c['strategy'] == 'adaptive' for c in protocol['runs'])
                and set(ids) == {p['adaptive_run_id'] for p in design['pairs']},
                'Fresh candidate protocol population mismatch')
        return
    launch = reference(manifest['adaptive_launch_receipt'])
    require(launch['runtime'] == manifest['adaptive_runtime'] and
            launch['manifest_sha256'] == manifest['adaptive_protocol']['sha256'] and
            Path(launch['manifest']).resolve() == Path(manifest['adaptive_protocol']['path']).resolve(),
            'Candidate launch does not attest exact protocol/runtime')
    require(Path(launch['ledger']).resolve() == Path(manifest['canonical_ledger']).resolve(),
            'Candidate launch used different ledger')
    from adaptive_testgen.generation.engine import RunConfig, config_dict
    ids = [digest(config_dict(RunConfig(**c)))[:24] for c in protocol['runs']]
    require(len(ids) == len(set(ids)) and all(c['strategy'] == 'adaptive' for c in protocol['runs']),
            'Candidate protocol must contain unique adaptive cases only')
    require(ids == launch['ordered_run_ids'] and
            set(ids) == {p['adaptive_run_id'] for p in design['pairs']},
            'Candidate launch/design population mismatch')


def validate_mixed_launch(manifest: dict[str, Any], design: dict[str, Any],
                          adaptive_protocol: dict[str, Any], native_protocol: dict[str, Any]) -> dict[str, Any]:
    """One real prospective receipt, without manufacturing per-arm history."""
    launch = reference(manifest['paired_launch_receipt'])
    for key in ('adaptive_protocol', 'native_protocol', 'design'):
        require(launch.get(key) == manifest[key], 'Mixed launch differs from '+key)
    require(launch['runtime'] == manifest['adaptive_runtime'] == manifest['native_runtime'],
            'Mixed launch runtime differs between arms')
    require(Path(launch['ledger']).resolve() == Path(manifest['canonical_ledger']).resolve(),
            'Mixed launch uses different canonical ledger')
    require(native_protocol.get('design') == manifest['design']
            and native_protocol.get('comparison_policy') == manifest['comparison_policy'],
            'Fresh native protocol does not bind prospective design/policy')
    from adaptive_testgen.generation.engine import RunConfig, config_dict
    adaptive_ids = [digest(config_dict(RunConfig(**c)))[:24] for c in adaptive_protocol['runs']]
    native_ids = [c['run_id'] for c in native_protocol['cases']]
    tasks = launch['ordered_tasks']
    require(tasks == design['ordered_tasks'], 'Mixed launch order differs from design')
    require(len(tasks) == len(adaptive_ids)+len(native_ids)
            and len({(t['arm'], t['run_id']) for t in tasks}) == len(tasks)
            and {t['run_id'] for t in tasks if t['arm'] == 'adaptive'} == set(adaptive_ids)
            and {t['run_id'] for t in tasks if t['arm'] == 'native'} == set(native_ids)
            and all(t['arm'] in {'adaptive', 'native'} for t in tasks),
            'Mixed launch missing, extra or duplicate tasks')
    require(set(adaptive_ids).isdisjoint(native_ids), 'Mixed run ID collision')
    return launch


def validate_fresh_pair(case: dict[str, Any], cell: dict[str, Any], config: dict[str, Any]) -> None:
    from adaptive_testgen.generation.engine import RunConfig, config_dict
    expected = config_dict(RunConfig(**case['adaptive_config']))
    require(expected == case['adaptive_config'] == config
            and digest(expected)[:24] == case['adaptive_run_id'] == cell['adaptive_run_id'],
            'Fresh native pairing differs from canonical candidate config/ID')
    require(expected['strategy'] == 'adaptive' and expected.get('qualname') is None
            and expected['repeat'] == cell['repeat'] == case['repeat']
            and expected['project_root'] == cell['project_root'] == case['config']['project_root']
            and expected['target_file'] == cell['target_file'] == case['target_file']
            and case['config']['module_files'] == [cell['target_file']],
            'Fresh native pairing source/scope/repeat differs')
    require('adaptive_result' not in case, 'Fresh native case cannot bind historical adaptive results')


def load_inputs(manifest: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any], dict[str, Any], dict[str, Any], dict[str,str]]:
    design = reference(manifest['design'])
    fresh = design.get('mode') == 'fresh_paired_validation'
    require(manifest['scope'] == design['scope'] and
            ((fresh and design['scope'] == 'validation') or
             (design['mode'] == 'development_known_native_baseline' and design['scope'] == 'development')),
            'Unsupported paired scope/mode')
    if fresh:
        require(not design.get('historical_adaptive_empty_run_ids'), 'Fresh validation cannot exempt historical IDs')
    adaptive_protocol = reference(manifest['adaptive_protocol'])
    native_protocol = reference(manifest['native_protocol'])
    policy = manifest['comparison_policy']
    require(file_hash(Path(policy['path']))==policy['sha256'], 'Comparison policy document changed')
    validate_prospective_bindings(manifest, design, adaptive_protocol)
    # Preserve the native protocol's own historical policy, not the new reuse policy.
    old_policy = native_protocol['comparison_policy']
    require(file_hash(Path(old_policy['path'])) == old_policy['sha256'], 'Historical native policy changed')
    branch_gate = reference(manifest['adaptive_branch_gate'])
    launch = (validate_mixed_launch(manifest, design, adaptive_protocol, native_protocol) if fresh
              else reference(manifest['native_launch_receipt']))
    replay_receipt = reference(manifest['canonical_replay_receipt'])
    require(replay_receipt['runtime']==manifest['evaluation_runtime'] and replay_receipt['timeout']==30
            and replay_receipt['stability_repeats']==2, 'Canonical replay invocation differs from shared30s/two-replay policy')
    require(not native_protocol['dry_run_only'] and native_protocol['runtime_commit']==manifest['native_runtime']['commit'],
            'Native protocol still draft or wrong runtime')
    require(native_protocol['model']=={'name':'gpt-6-luna','reasoning':'none','max_output_tokens':2048}, 'Native model policy differs')
    require(Path(native_protocol['campaign']).is_absolute(), 'Missing canonical campaign path')
    campaign = read(Path(native_protocol['campaign']))
    require((Path(native_protocol['campaign']).parent/Path(campaign['ledger'])).resolve()==Path(manifest['canonical_ledger']).resolve(), 'Different canonical campaign ledger')
    # The launch receipt must attest the actual adapter and all prepared environments.
    require(launch['runtime']==manifest['native_runtime'], 'Native launch adapter freeze mismatch')
    if not fresh:
        require(launch['manifest_sha256']==manifest['native_protocol']['sha256']
                and Path(launch['manifest']).resolve()==Path(manifest['native_protocol']['path']).resolve(),
                'Native launch not bound to exact prospective protocol')
    require(Path(launch['ledger']).resolve()==Path(manifest['canonical_ledger']).resolve(), 'Launch uses different campaign ledger')
    for name in ('adaptive_runtime','native_runtime','evaluation_runtime'):
        require(manifest[name]['dirty'] is False and len(manifest[name]['commit'])==40
                and bool(manifest[name]['source_files']), 'Missing clean runtime freeze')
    require(adaptive_protocol['runtime_commit']==manifest['adaptive_runtime']['commit'], 'Adaptive freeze mismatch')
    for path in ('src/adaptive_testgen/schema.py','src/adaptive_testgen/execution/runner.py',
                 'src/adaptive_testgen/execution/_worker.py','src/adaptive_testgen/execution/_isolate.py'):
        require(manifest['adaptive_runtime']['source_files'][path] == manifest['evaluation_runtime']['source_files'][path],
                'Canonical measurement implementation changed between arms')
    verify_hashes(branch_gate['provenance'])
    branch_protocol = str(Path(manifest['adaptive_protocol']['path']).resolve())
    require({str(Path(p).resolve()):h for p,h in branch_gate['provenance'].items()}.get(branch_protocol)
            == manifest['adaptive_protocol']['sha256'], 'Mechanism gate belongs to different adaptive protocol')
    from adaptive_testgen.baselines.coverup import UPSTREAM_COMMIT
    from adaptive_testgen.evaluation.coverup_replay import inspect_native
    from adaptive_testgen.generation.engine import RunConfig, config_dict, project_hashes
    from adaptive_testgen.runtime.formal import environment_fingerprint
    plans = {digest(config_dict(RunConfig(**c)))[:24]:config_dict(RunConfig(**c))
             for c in adaptive_protocol['runs'] if c['strategy']=='adaptive'}
    cases = {c['run_id']:c for c in native_protocol['cases']}
    cells = manifest['cells']
    require(set(replay_receipt['results'])==set(cases), 'Replay receipt missing declared native IDs')
    if not fresh:
        require(launch['ordered_run_ids']==[c['run_id'] for c in native_protocol['cases']], 'Native order changed')
    require(len(cases)==len(native_protocol['cases'])==len(design['pairs'])==len(plans), 'Wrong protocol population')
    validate_design_cells(design, cells)
    require(set(plans)=={c['adaptive_run_id'] for c in cells} and set(cases)=={c['native_run_id'] for c in cells},
            'Comparison mixes missing, extra, or old pilot runs')
    adaptive, native = {}, {}
    reference_names = ['design','adaptive_protocol','native_protocol','adaptive_branch_gate',
                       'canonical_replay_receipt','comparison_policy']
    reference_names += ['paired_launch_receipt'] if fresh else ['adaptive_launch_receipt','native_launch_receipt']
    hashes = {str(Path(manifest[name]['path']).resolve()):manifest[name]['sha256'] for name in reference_names}
    hashes[str(Path(old_policy['path']).resolve())] = old_policy['sha256']
    hashes[str(Path(native_protocol['campaign']).resolve())] = file_hash(Path(native_protocol['campaign']))
    hashes.update(branch_gate['provenance'])
    project_cache, env_cache = {}, {}
    for cell in cells:
        arid, nrid = cell['adaptive_run_id'], cell['native_run_id']
        a = reference(cell['adaptive_result'])
        attach_empty_inventory_proof(design, cell, a, hashes)
        hashes[str(Path(cell['adaptive_result']['path']).resolve())] = cell['adaptive_result']['sha256']
        case = cases[nrid]
        require(case['repeat']==cell['repeat'], 'Native/new-candidate repeat pairing differs')
        if fresh:
            validate_fresh_pair(case, cell, plans[arid])
        else:
            # Historical native pairing stays immutable; validate its original reference independently.
            historical = reference(case['adaptive_result'])
            require(historical['run_id'] == case['adaptive_run_id']
                    and historical['config']['strategy'] == 'adaptive'
                    and historical['config']['repeat'] == cell['repeat']
                    and historical['config']['target_file'] == cell['target_file']
                    and historical['config']['project_root'] == cell['project_root'],
                    'Historical native pairing evidence differs')
            hashes[str(Path(case['adaptive_result']['path']).resolve())] = case['adaptive_result']['sha256']
        artifact = Path(cell['native_artifact']).resolve()
        require(artifact == Path(case['output']).resolve()/'adaptation-result.json', 'Native output root differs')
        replay_ref = replay_receipt['results'][nrid]
        if replay_ref.get('status')=='unavailable':
            require(file_hash(Path(replay_ref['evidence']['path']))==replay_ref['evidence']['sha256'], 'Unavailable replay evidence changed')
            require(bool(replay_ref['reason']), 'Unavailable replay requires concrete reason')
            require(a['config']==plans[arid] and a['fingerprints']['generator']==manifest['adaptive_runtime'], 'Wrong adaptive generation')
            require(a['fingerprints']['config']==digest(a['config']) and arid==digest(a['config'])[:24], 'Adaptive ID mismatch')
            require(case['config']['project_root']==cell['project_root'] and case['target_file']==cell['target_file'], 'Unavailable case scope mismatch')
            validate_caps(a['config'],case['config'])
            require(a['fingerprints']['project']==project_hashes(Path(cell['project_root'])), 'Adaptive original source changed')
            require(a['fingerprints']['environment']==cell['canonical_environment_fingerprint']
                    ==environment_fingerprint(a['config']['python']), 'Adaptive environment changed')
            require(file_hash(Path(cell['project_root'])/cell['target_file'])==cell['source_sha256'], 'Original source changed')
            adaptive[arid] = a
            native[nrid] = {'run_id':nrid,'comparison_unavailable':True,'reason':replay_ref['reason'],
                            'evidence':replay_ref['evidence']}
            hashes[str(Path(replay_ref['evidence']['path']).resolve())] = replay_ref['evidence']['sha256']
            continue
        require(Path(replay_ref['path']).resolve()==Path(cell['native_replay_result']).resolve(), 'Replay result path differs')
        reference(replay_ref)
        inspected = inspect_native(artifact)
        raw = inspected['native']
        npath = Path(cell['native_replay_result'])
        n = read(npath)
        hashes[str(artifact)] = file_hash(artifact)
        hashes[str(npath.resolve())] = file_hash(npath)
        require(raw['config']==case['config'] and raw['run_id']==nrid and raw['source_hashes']==case['source_hashes'],
                'Native raw identity/source differs from prospective case')
        require(raw['upstream_commit']==UPSTREAM_COMMIT, 'Unexpected upstream algorithm revision')
        require(n['run_id']==nrid and n['native_generation']==raw, 'Native replay not derived from exact raw artifact')
        require(n['baseline_kind']=='coverup_native' and n['measurement_schema']=='canonical-source-v2', 'Wrong native measurement')
        ep = n['evaluation_provenance']
        if n['valid']:
            measured = n['final_execution'] if n['native_accepted_test_files'] else ep['initial_execution']
            replays = measured['details']['replay']
            require(len(replays)==2 and all(r['outcome']==('passed' if n['native_accepted_test_files'] else 'no_tests') for r in replays),
                    'Native valid endpoint lacks two successful replay records')
            require(all(r['coverage']==measured['coverage'] for r in replays), 'Native replay coverage was not stable')
        require(ep['generator']==manifest['evaluation_runtime'] and ep['api_calls']==0 and ep['ledger_writes']==0,
                'Canonical evaluator differs from freeze')
        for ref in ep['original_artifacts'].values():
            require(file_hash(Path(ref['path']))==ref['sha256'], 'Native replay suite/artifact changed')
        require(ep['original_artifacts']==inspected['artifacts'], 'Native artifact inventory changed after replay')
        require(a['config']==plans[arid] and a['fingerprints']['generator']==manifest['adaptive_runtime'], 'Wrong adaptive generation')
        require(a['fingerprints']['config']==digest(a['config']) and arid==digest(a['config'])[:24], 'Adaptive ID mismatch')
        c, nc = a['config'], raw['config']
        validate_caps(c,nc)
        require(nc['module_files']==[cell['target_file']] and c['qualname'] is None and n['config']['qualname'] is None,
                'Require identical one-module scope')
        require(c['project_root']==nc['project_root']==cell['project_root'], 'Project root mismatch')
        require(cell['module_id']==cell['project_root']+'::'+cell['target_file'], 'Module identity mismatch')
        require(c['python']==case['canonical_python']==n['config']['python'], 'Canonical interpreter differs')
        root = cell['project_root']
        if root not in project_cache:
            project_cache[root] = project_hashes(Path(root))
        if c['python'] not in env_cache:
            env_cache[c['python']] = environment_fingerprint(c['python'])
        require(a['fingerprints']['project']==n['fingerprints']['project']==project_cache[root], 'Canonical source tree differs')
        expected_env = cell['canonical_environment_fingerprint']
        require(a['fingerprints']['environment']==n['fingerprints']['environment']==env_cache[c['python']]
                ==case['canonical_environment_fingerprint']==expected_env, 'Canonical environment differs')
        require(file_hash(Path(root)/cell['target_file'])==cell['source_sha256'], 'Target source changed')
        require(launch['native_environments'][nc['python']]==case['native_environment_fingerprint'], 'Native environment not attested')
        if nc['python'] not in env_cache:
            env_cache[nc['python']] = environment_fingerprint(nc['python'])
        require(env_cache[nc['python']]==case['native_environment_fingerprint'], 'Native environment changed')
        for r in (a,n):
            require({digest(t) for t in r['initial_coverage']['universe']} == {digest(t) for t in r['coverage']['universe']},
                    'Original universe drifted during generation/evaluation')
        adaptive[arid], native[nrid] = a,n
    for cell in cells:
        expected = next(m['universe_sha256'] for m in design['modules'] if m['module_id'] == cell['module_id'])
        require(legacy.coverage_universe_hash(adaptive[cell['adaptive_run_id']]) == expected,
                'Measured universe differs from prospective preflight')
    return design,cells,adaptive,native,branch_gate,hashes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--ledger', type=Path, required=True)
    parser.add_argument('--audit-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), 'Output already exists')
    manifest = read(args.manifest)
    design, cells, adaptive, native, branch, hashes = load_inputs(manifest)
    ledger = read(args.ledger)
    canonical = read(Path(manifest['canonical_ledger']))
    require(all(ledger[k] == canonical[k] for k in ('signature','prices','limits')),
            'Ledger snapshot differs from canonical campaign')
    ids = {**dict.fromkeys(adaptive, 'adaptive'), **dict.fromkeys(native, 'native')}
    def selected(x: dict[str, Any]) -> dict[str, Any]:
        return {qid:r for qid,r in x['requests'].items() if r['run_id'] in ids}
    require(selected(ledger) == selected(canonical), 'Ledger snapshot alters selected requests')
    usage, request_hashes = legacy.usage_rows(ids, ledger, args.audit_dir)
    from adaptive_testgen.evaluation import paired_bounds
    core_path = Path(paired_bounds.__file__).resolve()
    hashes[str(core_path)] = file_hash(core_path)
    result = paired_bounds.evaluate_bounds(design, cells, adaptive, native, branch)
    result['usage'] = usage
    result['usage_totals'] = {arm: {k: sum(r[k] for r in usage if r['arm'] == arm) for k in
        ('calls', 'input_tokens', 'output_tokens', 'cached_tokens', 'known_usd',
         'unknown_input_bound', 'unknown_output_bound', 'unknown_reserved_tokens', 'unknown_reserved_usd')}
        for arm in ('adaptive', 'native')}
    result['decoding_policy'] = ('Normal Luna none/temp0/2048 both arms; native always temp0; '
                                'shared-engine format repair may use temp0.7/top_p0.95. Exact request evidence retained.')
    result['pending_request_ids'] = [q['request_id'] for r in usage for q in r['unknown_requests']
                                     if q['status'] == 'pending']
    if result['pending_request_ids']:
        result['decision'] = 'evidence_incomplete'
    result['reuse_scope'] = design['mode']
    hashes.update(request_hashes)
    hashes.update({str(p.resolve()):file_hash(p) for p in
                   (args.manifest, args.ledger, Path(__file__),
                    Path(__file__).with_name('compare-native-coverup.py'))})
    result['provenance'] = hashes
    verify_hashes(hashes)
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output/'comparison.json').open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
    with (args.output/'modules.csv').open('x', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['module_id', 'result_json'])
        for row in result['modules']:
            writer.writerow([row['module_id'], json.dumps(row, sort_keys=True)])
    print(json.dumps({'decision':result['decision'], 'output':str(args.output)}))


if __name__ == '__main__':
    main()
