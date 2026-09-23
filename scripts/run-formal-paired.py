#!/usr/bin/env python3
"""Guarded formal 648-run mixed scheduler; never implicitly resume or change limits."""
from __future__ import annotations

import argparse
import asyncio
import fcntl
import importlib.util
import json
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from typing import Any


def helper(name: str) -> Any:
    spec = importlib.util.spec_from_file_location('formal_' + name.replace('-', '_'),
                                                Path(__file__).with_name(name + '.py'))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


common = helper('run-paired-adaptive')
require, read, digest = common.require, common.read, common.digest
reference, file_hash = common.reference, common.file_hash


def validate_manifest(manifest: dict[str, Any], seal: dict[str, Any], expected: dict[str, Any]) -> None:
    require(manifest['scope'] == 'formal' and manifest.get('dry_run_only') is False and
            not manifest.get('launch_hold_reasons') and seal['status'] == 'sealed', 'Formal launch remains guarded')
    require(seal['runtime'] == manifest['runtime'], 'Seal runtime differs')
    require(expected['identity_complete'] is True and expected['expected_run_count'] == 648 and
            expected['engine_run_count'] == 576 and expected['native_run_count'] == 72 and
            len(expected['runs']) == 648 and len({r['run_id'] for r in expected['runs']}) == 648,
            'Complete distinct 648 matrix required')
    require(expected['sum_call_ceilings'] == 7776 and expected['sum_token_ceilings'] == 81000000
            and expected['sum_usd_ceilings'] == 97.2, 'Formal ceilings differ')
    require(manifest['model'] == {'name': 'gpt-6-luna', 'reasoning': 'none', 'max_output_tokens': 2048},
            'Formal model differs')
    policy = manifest['scheduling']
    require(policy['concurrency'] == 4 and policy['rpm'] == 60 and policy['tpm'] == 200000
            and policy['policy'] == 'asyncio_lock_fifo_tpm_acquisition_v1', 'Shared FIFO4 required')


def verify_rebuilt_matrix(expected: dict[str, Any], rebuilt: dict[str, Any]) -> None:
    require(set(expected) - {'provenance'} == set(rebuilt), 'Matrix schema differs from frozen builder')
    require({k: v for k, v in expected.items() if k != 'provenance'} == rebuilt,
            'Matrix identity, fixed sample or control graph differs from exact reconstruction')


def verify_method_source(formal: dict[str, Any], fresh: dict[str, Any]) -> None:
    require(formal['dirty'] is False and fresh['dirty'] is False and len(formal['commit']) == 40 and
            len(fresh['commit']) == 40, 'Clean full runtime provenance required')
    require(len(formal['source_files']) == 49 and formal['source_files'] == fresh['source_files'],
            'Formal source differs from the validated fresh method')


def verify_current_sources(expected: dict[str, Any], proof: dict[str, Any], reader: Any) -> None:
    current: dict[str, Any] = {}
    for tid, target in expected['target_metadata'].items():
        root = target['project_root']
        if root not in current:
            current[root] = reader(Path(root))
        require(current[root] == proof['projects'][root] == expected['source_inventory'][tid],
                'Actual original project source changed since preflight')
        require(file_hash(Path(root)/target['target_file']) == target['source_sha256'],
                'Actual target source changed since selection')


def run(args: argparse.Namespace, locked_ledger: Path) -> None:
    seal_path = args.seal.resolve(strict=True)
    seal = read(seal_path)
    require(not seal.get('verification_only', False) or args.check_only,
            'Provisional seal permits check-only, never generation')
    common.verify_hashes(seal['files'])
    manifest = reference(seal['manifest'])
    expected = reference(manifest['expected'])
    validate_manifest(manifest, seal, expected)
    for name in ('run-formal-paired.py', 'run-fresh-paired-validation.py', 'run-fair-batch.py',
                 'run-paired-adaptive.py', 'build-formal-paired-matrix.py',
                 'verify-campaign-limit-revision.py', 'verify-fresh-paired-decision.py'):
        path = Path(__file__).with_name(name).resolve()
        require(seal['files'].get(str(path)) == file_hash(path), 'Launcher dependency absent from seal: '+name)
    def bound(ref: dict[str, str]) -> dict[str, Any]:
        require(seal['files'].get(str(Path(ref['path']).resolve())) == ref['sha256'], 'Reference absent from seal')
        return reference(ref)
    bound(seal['manifest'])
    bound(manifest['expected'])
    fair = helper('run-fair-batch')
    runtime = fair.validate_runtime(Path(manifest['runtime_path']), manifest['runtime_commit'])
    require(Path(__file__).resolve().is_relative_to(runtime/'scripts'), 'Launcher must execute from sealed runtime')
    require(not any(n == 'adaptive_testgen' or n.startswith('adaptive_testgen.') for n in sys.modules),
            'Runtime package must be imported fresh')
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(runtime/'src'))
    from adaptive_testgen.baselines.coverup import CoverUpConfig, run_coverup
    from adaptive_testgen.generation.engine import (
        GenerationRun,
        RunConfig,
        code_provenance,
        project_hashes,
    )
    from adaptive_testgen.generation.models import OpenAIResponsesModel
    from adaptive_testgen.runtime.campaign import load_campaign
    from adaptive_testgen.runtime.formal import environment_fingerprint
    from adaptive_testgen.runtime.storage import atomic_json

    require(code_provenance() == manifest['runtime'], 'Loaded source differs from sealed runtime')
    analysis_bundle = bound(seal['analysis_bundle'])
    analysis_verification = bound(seal['analysis_verification'])
    verifier = helper('verify-formal-analysis-bundle')
    verifier.validate_contract(analysis_bundle, runtime, manifest['runtime'], verifier.inventory(runtime))
    require(analysis_verification['status'] == 'implementation_verified' and
            analysis_verification['bundle'] == seal['analysis_bundle'] and
            analysis_verification['runtime'] == manifest['runtime'] and
            analysis_verification['exit_code'] == analysis_verification['api_calls'] ==
            analysis_verification['ledger_writes'] == 0 and
            analysis_verification['formal_outcomes_verified'] is False,
            'Formal analysis implementation verification differs')
    for key in ('log', 'junit'):
        value = analysis_verification[key]
        require(seal['files'].get(str(Path(value['path']).resolve())) == value['sha256'] and
                file_hash(Path(value['path'])) == value['sha256'], 'Unbound analysis test evidence')
    verifier.validate_junit(Path(analysis_verification['junit']['path']))
    protocol = seal['analysis_protocol']
    require(seal['files'].get(str(Path(protocol['path']).resolve())) == protocol['sha256'] and
            file_hash(Path(protocol['path'])) == protocol['sha256'], 'Unbound formal analysis protocol')
    inputs = {k: bound(manifest['matrix_inputs'][k]) for k in ('original', 'auxiliary', 'native_environments')}
    for value in manifest['matrix_inputs'].values():
        require(expected['provenance'].get(str(Path(value['path']).resolve())) == value['sha256'],
                'Matrix provenance does not bind original inputs')
    builder = helper('build-formal-paired-matrix')
    rebuilt = builder.build(inputs['original'], inputs['auxiliary'], label=expected['budget_label'],
                            native_mapping=inputs['native_environments'])
    verify_rebuilt_matrix(expected, rebuilt)
    decision_path = Path(seal['validation_decision']['path'])
    bound(seal['validation_decision'])
    decision = helper('verify-fresh-paired-decision').verify_receipt(decision_path)
    require(decision['passed'] is True, 'Fresh validation verification did not pass')
    common.verify_hashes(decision['evidence_files'])
    require(all(seal['files'].get(str(Path(p).resolve())) == h for p, h in decision['evidence_files'].items()),
            'Fresh validation raw evidence absent from seal')
    verify_method_source(manifest['runtime'], decision['fresh_runtime'])
    proof = bound(seal['preflight'])
    require(proof['passed'] is True and proof['runtime'] == manifest['runtime'] and
            proof['expected_sha256'] == manifest['expected']['sha256'] and
            proof['ordered_run_ids'] == [r['run_id'] for r in expected['runs']], 'Formal preflight differs')
    common.verify_hashes(proof['evidence_hashes'])
    require(all(seal['files'].get(str(Path(p).resolve())) == h for p, h in proof['evidence_hashes'].items()),
            'Preflight transitive evidence absent from seal')
    metadata = expected['target_metadata']
    require(set(proof['module_universe_hashes']) == set(metadata) and
            all(isinstance(h, str) and len(h) == 64 for h in proof['module_universe_hashes'].values()),
            'Missing canonical module universes')
    projects = {t['project_root'] for t in metadata.values()}
    pythons = {t['python'] for t in metadata.values()}
    require(set(proof['projects']) == projects and set(proof['environments']) == pythons,
            'Incomplete formal source/environment preflight')
    for tid, target in metadata.items():
        require(expected['source_inventory'][tid] == proof['projects'][target['project_root']],
                'Preflight original source differs')
    for python in pythons:
        require(environment_fingerprint(python) == proof['environments'][python], 'Canonical environment changed')
    native_envs = {}
    for row in expected['runs']:
        if row['runner_kind'] == 'native_coverup':
            python = row['config']['python']
            if python not in native_envs:
                native_envs[python] = environment_fingerprint(python)
    require(native_envs == proof['native_environments'], 'Native environment changed')
    campaign = bound(manifest['campaign_ref'])
    campaign_path = Path(manifest['campaign_ref']['path']).resolve()
    original_ref = manifest['authorized_original_campaign']
    bound(original_ref)
    if campaign_path != Path(original_ref['path']).resolve():
        revision = helper('verify-campaign-limit-revision').verify(campaign_path, Path(original_ref['path']))
        common.verify_hashes(revision['evidence_files'])
        require(all(seal['files'].get(str(Path(p).resolve())) == h for p, h in revision['evidence_files'].items()),
                'Administrative revision evidence absent from seal')
    else:
        require(manifest['campaign_ref'] == original_ref, 'Original campaign hash differs')
    require((campaign_path.parent/campaign['ledger']).resolve(strict=True) == locked_ledger ==
            Path(manifest['canonical_ledger']).resolve(strict=True), 'Different canonical ledger')
    ids = [r['run_id'] for r in expected['runs']]
    ceilings = [dict(r['config'], wall_seconds=r['config'].get('wall_seconds', r['config'].get('timeout')))
                for r in expected['runs']]
    totals = common.validate_budget(campaign, read(locked_ledger), ceilings, ids, time.time())
    outputs = [Path(manifest[k]) for k in ('output_root', 'adaptive_output_root', 'native_output_root')]
    require(all(p.is_absolute() and not p.exists() for p in outputs) and len(set(outputs)) == 3,
            'Distinct fresh output roots required')
    require(not args.receipt.exists(), 'Formal launch already recorded')
    common.verify_hashes(seal['files'])
    verify_current_sources(expected, proof, project_hashes)
    if args.check_only:
        print(json.dumps({'passed': True, 'runs': 648, 'api_calls': 0, 'totals': totals}))
        return
    tasks = [{'arm': 'native' if r['runner_kind'] == 'native_coverup' else 'adaptive', 'run_id': r['run_id']}
             for r in expected['runs']]
    receipt = {'schema_version': 1, 'seal': {'path': str(seal_path), 'sha256': file_hash(seal_path)},
               'manifest': seal['manifest'], 'expected': manifest['expected'], 'runtime': manifest['runtime'],
               'validation_decision': seal['validation_decision'], 'preflight': seal['preflight'],
               'ordered_tasks': tasks, 'ledger': str(locked_ledger), 'native_environments': native_envs,
               'model': manifest['model'], 'scheduling': manifest['scheduling'], 'totals_before': totals,
               'ledger_before_sha256': file_hash(locked_ledger), 'started_at': time.time()}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open('x') as stream:
        json.dump(receipt, stream, indent=2)
    for path in outputs:
        path.mkdir(parents=True, exist_ok=False)
    rows_by_id = {r['run_id']: r for r in expected['runs']}
    async def execute() -> list[dict[str, Any]]:
        ledger = load_campaign(campaign_path)
        model = OpenAIResponsesModel(ledger, locked_ledger.parent/'api-calls', model='gpt-6-luna',
                                    reasoning='none', max_output_tokens=2048, concurrency=4, rpm=60, tpm=200000)
        model.tpm = fair.FIFOLimiter(model.tpm)
        execution = asyncio.Semaphore(4)
        async def engine(rid: str, shared: Any) -> dict[str, Any]:
            return await GenerationRun(RunConfig(**rows_by_id[rid]['config']), shared, outputs[1]/rid,
                                       execution_semaphore=execution).run()
        async def native(rid: str, shared: Any) -> dict[str, Any]:
            values = rows_by_id[rid]['config']
            config = CoverUpConfig(**dict(values, module_files=tuple(values['module_files'])))
            return await run_coverup(config, shared, outputs[2]/rid)
        return await helper('run-fresh-paired-validation').run_mixed(tasks, model, engine, native,
                       lambda rows: atomic_json(outputs[0]/'batch-progress.json', rows))
    rows = asyncio.run(execute())
    atomic_json(outputs[0]/'batch-status.json', rows)
    common.verify_hashes(seal['files'])
    if any(r['status'] != 'completed' for r in rows):
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seal', required=True, type=Path)
    parser.add_argument('--receipt', required=True, type=Path)
    parser.add_argument('--check-only', action='store_true')
    args = parser.parse_args()
    manifest = reference(read(args.seal)['manifest'])
    ledger = Path(manifest['canonical_ledger']).resolve(strict=True)
    with ExitStack() as stack:
        for path in (ledger.with_name(ledger.name+'.paired-launch.lock'), ledger.with_suffix('.formal-dispatch.lock')):
            lock = stack.enter_context(path.open('a+'))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args, ledger)


if __name__ == '__main__':
    main()
