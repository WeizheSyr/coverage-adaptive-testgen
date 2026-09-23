#!/usr/bin/env python3
"""Validate every raw formal engine endpoint before secondary-control arithmetic."""
from __future__ import annotations

import argparse
import importlib.util
import json
from collections import Counter
from pathlib import Path
from typing import Any


def helper(name: str) -> Any:
    spec = importlib.util.spec_from_file_location('engine_normalize_'+name.replace('-', '_'),
                                                Path(__file__).with_name(name+'.py'))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


primary = helper('analyze-formal-paired-coverage')
legacy = primary.legacy
require, digest, file_hash = primary.require, primary.digest, primary.file_hash


def normalize_endpoint(plan: dict[str, Any], result: dict[str, Any], envelope: dict[str, Any],
                       module: dict[str, Any], runtime: dict[str, Any],
                       usage: dict[str, Any]) -> dict[str, Any]:
    """Pure validation: callers additionally verify files and live source/environment identity."""
    from adaptive_testgen.evaluation.paired_bounds import (
        _canonical,
        _checkpoint_empty,
        _targets,
        universe_hash,
    )
    from adaptive_testgen.generation.engine import RunConfig, config_dict

    config = plan['config']
    parsed = RunConfig(**config)
    parsed.validate()
    require(config_dict(parsed) == config and digest(config)[:24] == plan['run_id'], 'Noncanonical planned engine ID')
    require(result['run_id'] == plan['run_id'] and result['config'] == config and
            result['fingerprints']['config'] == digest(config) and
            result['fingerprints']['generator'] == runtime, 'Wrong raw engine endpoint identity')
    state = envelope['state']
    require(envelope['sha256'] == digest(state) and state['result'] == result and
            state['run_id'] == result['run_id'] and state['config'] == config and
            state['fingerprints'] == result['fingerprints'] and
            state['candidates'] == result['candidates'], 'Checkpoint identity/result/checksum mismatch')
    require(type(result['valid']) is bool, 'Untyped endpoint validity')
    require(config['project_root'] == module['project_root'] and config['target_file'] == module['target_file']
            and config['qualname'] is None and config['repeat'] == plan['repeat'], 'Endpoint scope differs')
    require(result['fingerprints']['project'] == module['source_inventory'] and
            result['fingerprints']['environment'] == module['environment_fingerprint'], 'Source/environment differs')
    universe, _ = _targets(result['coverage'])
    require(_targets(result['initial_coverage'])[0] == universe and
            universe_hash(result['coverage']) == module['universe_sha256'], 'Original universe differs')
    require(all(t['path'] == config['target_file'] for t in result['coverage']['universe']), 'Wrong target scope')
    accepted = [c for c in result['candidates'] if c.get('accepted')]
    require(type(result['accepted_count']) is int and result['accepted_count'] == len(accepted), 'Accepted inventory differs')
    expected_suite = {c['filename']: c.get('admission_code', c['code']) for c in accepted}
    require(len(expected_suite) == len(accepted) and state['suite'] == expected_suite,
            'Checkpoint suite differs from exact accepted code')
    cell = {'target_file': config['target_file'], 'source_sha256': module['source_sha256']}
    if result['valid']:
        if result['accepted_count'] == 0 and result.get('final_execution') is None:
            proof = dict(cell, adaptive_empty_inventory_proof={
                'policy': 'checkpoint_empty_inventory_zero_v1',
                'checkpoint': {'path': 'caller_hash_verified_checkpoint', 'sha256': digest(envelope)},
                'envelope': envelope})
            require(_checkpoint_empty(result, proof), 'Invalid empty inventory proof')
        else:
            legacy.validate_endpoint(result)
            _canonical(result['final_execution'], cell, universe)
    # Invalid execution coverage is never converted to zero or a usable point.
    coverage = {}
    for metric in ('line', 'branch'):
        def selected(target: dict[str, Any], branch: bool = metric == 'branch') -> bool:
            return (target['end'] is not None) == branch
        coverage[metric] = {'total': sum(selected(t) for t in result['coverage']['universe']),
                            'covered': sum(selected(t) for t in result['coverage']['covered'])
                            if result['valid'] else None}
    require(usage['run_id'] == result['run_id'] and usage['arm'] == 'adaptive', 'Usage endpoint differs')
    inputs = [usage['input_tokens'], usage['input_tokens']+usage['unknown_input_bound']]
    outputs = [usage['output_tokens'], usage['output_tokens']+usage['unknown_output_bound']]
    return {'run_id': result['run_id'], 'valid': result['valid'], 'coverage': coverage,
            'usage': {'calls': usage['calls'], 'input_tokens': inputs, 'output_tokens': outputs,
                      'total_tokens': [inputs[i]+outputs[i] for i in range(2)],
                      'cost_usd': usage['cost_interval_usd']},
            'validity': 'valid_empty' if result['valid'] and not accepted else
                        'valid_nonempty' if result['valid'] else 'invalid_coverage_na',
            'stop_reason': result['stop_reason'], 'unknown_request_ids': usage['unknown_requests']}


def load(manifest: dict[str, Any], audit_dir: Path) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, str]]:
    hashes: dict[str, str] = {}
    def bound(ref: dict[str, str]) -> Any:
        value = legacy.reference(ref)
        hashes[str(Path(ref['path']).resolve())] = ref['sha256']
        return value
    expected, launch, seal, freeze = (bound(manifest[k]) for k in
                                     ('expected', 'launch_receipt', 'seal', 'analysis_freeze'))
    runtime = manifest['runtime']
    primary.verify_analysis_implementation(runtime, freeze)
    for name in ('normalize-formal-engine-results.py', 'formal-control-statistics.py'):
        path = Path(__file__).with_name(name).resolve()
        require(freeze['files'].get(str(path)) == file_hash(path), 'Normalizer/control helper absent from freeze')
    legacy.verify_hashes(freeze['files'])
    legacy.verify_hashes(seal['files'])
    hashes.update(freeze['files'])
    hashes.update(seal['files'])
    require(seal['status'] == 'sealed' and launch['seal'] == manifest['seal'] and
            launch['expected'] == manifest['expected'] and launch['runtime'] == seal['runtime'] == runtime,
            'Actual launch/seal/runtime differs')
    launch_manifest = bound(seal['manifest'])
    require(launch['manifest'] == seal['manifest'] and launch_manifest['expected'] == manifest['expected'] and
            launch_manifest['canonical_ledger'] == launch['ledger'], 'Wrong launch manifest')
    proof = bound(launch['preflight'])
    primary.validate_preflight(proof, manifest['expected'], runtime)
    legacy.verify_hashes(proof['evidence_hashes'])
    hashes.update(proof['evidence_hashes'])
    _, plans = primary.primary_design(expected, proof)
    tasks = [{'arm': 'native' if r['runner_kind'] == 'native_coverup' else 'adaptive', 'run_id': r['run_id']}
             for r in expected['runs']]
    require(launch['ordered_tasks'] == tasks, 'Actual complete launch order differs')
    engine = {rid: row for rid, row in plans.items() if row['runner_kind'] == 'engine'}
    require(len(engine) == 576, 'Wrong complete engine population')
    original_aux = bound(manifest['original_auxiliary_selection'])
    aux_path = str(Path(manifest['original_auxiliary_selection']['path']).resolve())
    require(expected['provenance'].get(aux_path) == manifest['original_auxiliary_selection']['sha256'] and
            {plans[e['treatment_run_id']]['target_id'] for e in expected['controls'] if e['analysis'] == 'support'} ==
            {m['target_id'] for m in original_aux['modules']}, 'Original auxiliary subset changed')
    ledger = bound(manifest['ledger_snapshot'])
    canonical = legacy.read(Path(launch['ledger']))
    require(all(canonical[k] == ledger[k] for k in ('prices', 'limits', 'signature')), 'Wrong canonical campaign')
    require({k: v for k, v in ledger['requests'].items() if v['run_id'] in engine} ==
            {k: v for k, v in canonical['requests'].items() if v['run_id'] in engine} and
            {k: v for k, v in ledger['runs'].items() if k in engine} ==
            {k: v for k, v in canonical['runs'].items() if k in engine}, 'Selected ledger records changed')
    usage, raw_hashes = primary.formal_usage(dict.fromkeys(engine, 'adaptive'), ledger, audit_dir)
    hashes.update(raw_hashes)
    usage_by_id = {r['run_id']: r for r in usage}
    from adaptive_testgen.generation.engine import project_hashes
    from adaptive_testgen.runtime.formal import environment_fingerprint
    projects: dict[str, Any] = {}
    environments: dict[str, str] = {}
    rows = []
    output_root = Path(launch_manifest['adaptive_output_root']).resolve()
    require({p.parent.name for p in output_root.glob('*/result.json')} == set(engine), 'Missing/extra raw engine population')
    for rid, plan in engine.items():
        config = plan['config']
        require({k: config[v] for k, v in [('usd', 'max_usd'), ('calls', 'max_calls'), ('tokens', 'max_tokens'),
                                        ('wall_seconds', 'wall_seconds')]} == primary.CAPS and
                config['timeout'] == 30 and config['stability_repeats'] == 2 and
                not config.get('initial_tests'), 'Formal engine budget/measurement policy differs')
        root, python = config['project_root'], config['python']
        if root not in projects:
            projects[root] = project_hashes(Path(root))
        if python not in environments:
            environments[python] = environment_fingerprint(python)
        require(projects[root] == proof['projects'][root] and
                environments[python] == proof['environments'][python], 'Prepared source/environment changed')
        target = expected['target_metadata'][plan['target_id']]
        require(target['project_root'] == root and target['target_file'] == config['target_file'], 'Expected target changed')
        source = Path(root)/config['target_file']
        require(file_hash(source) == target['source_sha256'], 'Original target bytes changed')
        hashes[str(source.resolve())] = target['source_sha256']
        path = output_root/rid/'result.json'
        checkpoint_path = path.with_name('checkpoint.json')
        result = bound({'path': str(path), 'sha256': file_hash(path)})
        checkpoint = bound({'path': str(checkpoint_path), 'sha256': file_hash(checkpoint_path)})
        module = dict(target, source_inventory=projects[root], environment_fingerprint=environments[python],
                      universe_sha256=proof['module_universe_hashes'][plan['target_id']])
        rows.append(normalize_endpoint(plan, result, checkpoint, module, runtime, usage_by_id[rid]))
    helper('formal-control-statistics').validate(expected, rows, strict=True)
    legacy.verify_hashes(hashes)
    return rows, expected, hashes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--audit-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), 'Refuse output overwrite')
    manifest_hash = file_hash(args.manifest)
    manifest = legacy.read(args.manifest)
    rows, expected, hashes = load(manifest, args.audit_dir)
    require(file_hash(args.manifest) == manifest_hash, 'Manifest changed during validation')
    hashes[str(args.manifest.resolve())] = manifest_hash
    result = {'schema_version': 1, 'scope': 'raw_verified_all576_engine_endpoints',
              'expected': manifest['expected'], 'runtime': manifest['runtime'], 'rows': rows,
              'expected_run_count': len(expected['runs']), 'engine_run_count': len(rows),
              'validity_counts': dict(Counter(r['validity'] for r in rows)), 'provenance': hashes,
              'limits': 'No inference or scientific pass gate; invalid coverage stays null. Feed rows to formal-control-statistics.'}
    legacy.verify_hashes(hashes)
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')


if __name__ == '__main__':
    main()
