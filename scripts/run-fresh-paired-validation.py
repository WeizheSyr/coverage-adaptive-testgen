#!/usr/bin/env python3
"""Launch one fresh mixed validation matrix with one shared FIFO provider."""
from __future__ import annotations

import argparse
import asyncio
import fcntl
import importlib.util
import json
import sys
import time
from pathlib import Path
from typing import Any


def helper(name: str) -> Any:
    spec = importlib.util.spec_from_file_location('fresh_' + name.replace('-', '_'),
                                                Path(__file__).with_name(name + '.py'))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


common = helper('run-paired-adaptive')
require = common.require
read = common.read
digest = common.digest
reference = common.reference
file_hash = common.file_hash


def validate_shape(manifest: dict[str, Any], design: dict[str, Any], adaptive: dict[str, Any],
                   native: dict[str, Any], configs: dict[str, Any]) -> None:
    for obj in (manifest, adaptive, native):
        require(obj.get('dry_run_only') is False and not obj.get('launch_hold_reasons'),
                'Protocol remains guarded')
        require(obj['runtime'] == manifest['runtime'], 'Arms must share one runtime')
    require(design['scope'] == 'validation' and design['mode'] == 'fresh_paired_validation',
            'Only fresh paired validation supported')
    require(design['repeat_ids'] == list(range(5)) and len(design['modules']) == 3 and
            len(design['pairs']) == 15, 'Expected three fixed modules times five repeats')
    require(adaptive['design'] == native['design'] == manifest['design'] and
            adaptive['native_protocol'] == manifest['native_protocol'] and
            adaptive['comparison_policy'] == native['comparison_policy'], 'Prospective references differ')
    require(len(configs) == len(adaptive['runs']) == len(native['cases']) == 15, 'Incomplete arm matrix')
    require(adaptive['ordered_run_ids'] == list(configs), 'Adaptive order differs')
    modules = {m['module_id']: m for m in design['modules']}
    require(len(modules) == 3, 'Duplicate modules')
    cases = {c['run_id']: c for c in native['cases']}
    require(len(cases) == 15 and set(cases).isdisjoint(configs), 'Duplicate native identity')
    seen: set[tuple[str, int]] = set()
    used_adaptive: set[str] = set()
    used_native: set[str] = set()
    for pair in design['pairs']:
        module = modules[pair['module_id']]
        key = (pair['module_id'], pair['repeat'])
        require(key not in seen, 'Duplicate pair cell')
        seen.add(key)
        rid, nid = pair['adaptive_run_id'], pair['native_run_id']
        require(rid not in used_adaptive and nid not in used_native, 'Repeated pair identity')
        used_adaptive.add(rid)
        used_native.add(nid)
        config, case = configs[rid], cases[nid]
        require(case['canonical_environment_fingerprint'] == module['canonical_environment_fingerprint'],
                'Native case canonical environment differs from design')
        require(case['adaptive_run_id'] == rid and case['adaptive_config'] == config and
                'adaptive_result' not in case, 'Fresh case must bind prospective candidate config')
        require(config['project_root'] == case['config']['project_root'] == module['project_root'] and
                config['target_file'] == case['target_file'] == module['target_file'] and
                config['repeat'] == case['repeat'] == case['config']['repeat'] == pair['repeat'] and
                config['python'] == case['canonical_python'] == module['canonical_python'] and
                case['config']['module_files'] == [module['target_file']], 'Pair identity differs')
        required = {'strategy': 'adaptive', 'qualname': None, 'history': 'reset',
                    'dependencies': 'prefetch', 'support_policy': 'shared_full',
                    'criterion_policy': 'branch_focus', 'format_repair_policy': 'compact_on_truncation',
                    'model_identity': 'gpt-6-luna:none', 'max_rounds': 20, 'max_stagnation': 5,
                    'max_calls': 28, 'max_tokens': 250000, 'max_usd': .25, 'wall_seconds': 1800}
        defaults = {'backend': 'bubblewrap', 'source_presentation': 'reconstruct', 'timeout': 30.,
                    'stability_repeats': 2, 'max_format_repairs': 2, 'max_tool_rounds': 4,
                    'initial_tests': None, 'history_seed': None, 'intervention': None,
                    'compression': None, 'compression_runtime': None}
        require(all(config.get(k) == v for k, v in required.items()) and
                all(config.get(k, v) == v for k, v in defaults.items()), 'Adaptive policy differs')
        require(all(case['config'].get(k) == v for k, v in
                    {'passes': 3, 'max_concurrency': 1, 'timeout': 1800, 'max_calls': 28,
                     'max_tokens': 250000, 'max_usd': .25}.items()), 'Native policy differs')
        require(Path(case['output']) == Path(native['output_root'])/nid, 'Native output identity differs')
    require(seen == {(m, r) for m in modules for r in range(5)} and
            used_adaptive == set(configs) and used_native == set(cases), 'Incomplete paired matrix')
    tasks = design['ordered_tasks']
    expected = {('adaptive', rid) for rid in configs} | {('native', rid) for rid in cases}
    require(len(tasks) == 30 and {(t['arm'], t['run_id']) for t in tasks} == expected,
            'Missing, duplicate or extra scheduled tasks')
    model = {'name': 'gpt-6-luna', 'reasoning': 'none', 'max_output_tokens': 2048}
    for obj in (manifest, adaptive, native):
        require(obj['model'] == model, 'Model differs')
        policy = obj['scheduling']
        require(policy['concurrency'] == 4 and policy['rpm'] == 60 and policy['tpm'] == 200000
                and policy['policy'] == 'asyncio_lock_fifo_tpm_acquisition_v1', 'Scheduling differs')
        require(Path(obj['canonical_ledger']).resolve() == Path(manifest['canonical_ledger']).resolve(),
                'Different canonical ledger')


async def run_mixed(tasks: list[dict[str, Any]], model: Any, adaptive_runner: Any,
                    native_runner: Any, write: Any) -> list[dict[str, Any]]:
    """Single event loop/model and bounded mixed case admission; never separate CLIs."""
    semaphore = asyncio.Semaphore(4)
    rows = [dict(t, task_id=t['run_id'], status='queued') for t in tasks]

    async def one(index: int, task: dict[str, Any]) -> None:
        row = rows[index]
        try:
            async with semaphore:
                row.update(status='running', started_at=time.time())
                write(rows)
                runner = adaptive_runner if task['arm'] == 'adaptive' else native_runner
                result = await runner(task['run_id'], model)
                require(result['run_id'] == task['run_id'], 'Completed identity changed')
                row['status'] = 'completed'
        except asyncio.CancelledError:
            row['status'] = 'cancelled'
            raise
        except Exception as error:
            row.update(status='failed', error_type=type(error).__name__)
        finally:
            row['finished_at'] = time.time()
            write(rows)

    await asyncio.gather(*(one(i, task) for i, task in enumerate(tasks)))
    return rows


def run(args: argparse.Namespace, locked_ledger: Path) -> None:
    manifest_path = args.manifest.resolve(strict=True)
    manifest = read(manifest_path)
    freeze = read(args.analysis_freeze)
    common.verify_hashes(freeze['files'])
    for path in (manifest_path, Path(__file__).resolve(),
                 Path(__file__).with_name('run-paired-adaptive.py').resolve(),
                 Path(__file__).with_name('run-fair-batch.py').resolve()):
        require(freeze['files'].get(str(path)) == file_hash(path), 'Launcher input absent from freeze')
    refs = {}
    for key in ('adaptive_protocol', 'native_protocol', 'design', 'preflight', 'campaign_ref'):
        ref = manifest[key]
        require(freeze['files'].get(str(Path(ref['path']).resolve())) == ref['sha256'],
                'Reference absent from freeze: '+key)
        refs[key] = reference(ref)
    adaptive, native, design, proof = (refs[k] for k in
                                      ('adaptive_protocol', 'native_protocol', 'design', 'preflight'))
    fair = helper('run-fair-batch')
    runtime = fair.validate_runtime(Path(manifest['runtime_path']), manifest['runtime_commit'])
    require(not any(n == 'adaptive_testgen' or n.startswith('adaptive_testgen.') for n in sys.modules),
            'Frozen package must be imported fresh')
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(runtime/'src'))
    from adaptive_testgen.baselines.coverup import UPSTREAM_COMMIT, CoverUpConfig, run_coverup
    from adaptive_testgen.generation.engine import (
        GenerationRun,
        RunConfig,
        code_provenance,
        config_dict,
        project_hashes,
    )
    from adaptive_testgen.generation.models import OpenAIResponsesModel
    from adaptive_testgen.runtime.campaign import load_campaign
    from adaptive_testgen.runtime.formal import environment_fingerprint
    from adaptive_testgen.runtime.storage import atomic_json

    require(code_provenance() == manifest['runtime'], 'Runtime provenance differs')
    configs = {}
    for row in adaptive['runs']:
        config = RunConfig(**row)
        config.validate()
        canonical = config_dict(config)
        configs[digest(canonical)[:24]] = canonical
    validate_shape(manifest, design, adaptive, native, configs)
    require(proof['passed'] is True and proof['runtime'] == manifest['runtime'] and
            proof['ordered_tasks'] == design['ordered_tasks'] and
            proof['adaptive_runs_sha256'] == digest(adaptive['runs']) and
            proof['native_cases_sha256'] == digest(native['cases']), 'Preflight differs')
    common.verify_hashes(proof['evidence_hashes'])
    require(proof['module_universe_hashes'] ==
            {m['module_id']: m['universe_sha256'] for m in design['modules']},
            'Preflight canonical universes differ from design')
    projects = {m['project_root'] for m in design['modules']}
    environments = {m['canonical_python'] for m in design['modules']}
    require(set(proof['projects']) == projects and set(proof['environments']) == environments,
            'Incomplete preflight inventory')
    for module in design['modules']:
        root, python = module['project_root'], module['canonical_python']
        require(project_hashes(Path(root)) == proof['projects'][root] == module['source_inventory'],
                'Original project changed')
        require(environment_fingerprint(python) == proof['environments'][python] ==
                module['canonical_environment_fingerprint'], 'Canonical environment changed')
        require(file_hash(Path(root)/module['target_file']) == module['source_sha256'],
                'Target source changed')
    native_envs = {}
    for case in native['cases']:
        config = CoverUpConfig(**dict(case['config'], module_files=tuple(case['config']['module_files'])))
        config.validate()
        root = Path(config.project_root)
        source = {str(p.relative_to(root)): file_hash(p) for p in sorted(root.rglob('*')) if p.is_file()}
        require(source == case['source_hashes'], 'Native source changed')
        require('coverup-'+digest({'config': case['config'], 'source': source, 'upstream': UPSTREAM_COMMIT})[:24]
                == case['run_id'], 'Native identity changed')
        if config.python not in native_envs:
            native_envs[config.python] = environment_fingerprint(config.python)
        require(native_envs[config.python] == case['native_environment_fingerprint'], 'Native environment changed')
    require(native_envs == proof['native_environments'], 'Native preflight environments differ')
    policy_ref = adaptive['comparison_policy']
    require(freeze['files'].get(str(Path(policy_ref['path']).resolve())) == policy_ref['sha256'] and
            file_hash(Path(policy_ref['path'])) == policy_ref['sha256'], 'Comparison policy not frozen')
    campaign_path = Path(manifest['campaign_ref']['path']).resolve()
    campaign = refs['campaign_ref']
    ledger_path = (campaign_path.parent/campaign['ledger']).resolve(strict=True)
    require(ledger_path == locked_ledger == Path(manifest['canonical_ledger']).resolve(strict=True),
            'Different campaign ledger')
    require(all(Path(p['campaign']).resolve() == campaign_path for p in (adaptive, native)),
            'Arms bind a different campaign')
    ids = [t['run_id'] for t in design['ordered_tasks']]
    ceilings = list(configs.values()) + [dict(c['config'], wall_seconds=c['config']['timeout'])
                                        for c in native['cases']]
    totals = common.validate_budget(campaign, read(ledger_path), ceilings, ids, time.time())
    outputs = [Path(p['output_root']) for p in (manifest, adaptive, native)]
    require(all(p.is_absolute() and not p.exists() for p in outputs) and len(set(outputs)) == 3,
            'Three distinct fresh output roots required')
    require(not args.receipt.exists(), 'Receipt already exists')
    if args.check_only:
        print(json.dumps({'passed': True, 'runs': 30, 'api_calls': 0, 'totals': totals}))
        return
    receipt = {'schema_version': 1, 'runtime': manifest['runtime'],
               **{k: manifest[k] for k in ('adaptive_protocol', 'native_protocol', 'design', 'preflight')},
               'ordered_tasks': design['ordered_tasks'], 'ledger': str(ledger_path),
               'native_environments': native_envs, 'model': manifest['model'],
               'scheduling': manifest['scheduling'], 'launcher_sha256': file_hash(Path(__file__)),
               'analysis_freeze': {'path': str(args.analysis_freeze.resolve()),
                                   'sha256': file_hash(args.analysis_freeze)},
               'ledger_before_sha256': file_hash(ledger_path), 'totals_before': totals,
               'started_at': time.time()}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open('x') as stream:
        json.dump(receipt, stream, indent=2)
    for path in outputs:
        path.mkdir(parents=True, exist_ok=False)

    async def execute() -> list[dict[str, Any]]:
        ledger = load_campaign(campaign_path)
        model = OpenAIResponsesModel(ledger, ledger_path.parent/'api-calls', model='gpt-6-luna',
                                    reasoning='none', max_output_tokens=2048, concurrency=4, rpm=60, tpm=200000)
        model.tpm = fair.FIFOLimiter(model.tpm)
        execution = asyncio.Semaphore(4)
        cases = {c['run_id']: c for c in native['cases']}
        async def run_adaptive(rid: str, shared: Any) -> dict[str, Any]:
            return await GenerationRun(RunConfig(**configs[rid]), shared, outputs[1]/rid,
                                       execution_semaphore=execution).run()
        async def run_native(rid: str, shared: Any) -> dict[str, Any]:
            case = cases[rid]
            config = CoverUpConfig(**dict(case['config'], module_files=tuple(case['config']['module_files'])))
            return await run_coverup(config, shared, Path(case['output']))
        return await run_mixed(design['ordered_tasks'], model, run_adaptive, run_native,
                               lambda rows: atomic_json(outputs[0]/'batch-progress.json', rows))
    rows = asyncio.run(execute())
    atomic_json(outputs[0]/'batch-status.json', rows)
    common.verify_hashes(freeze['files'])
    require(code_provenance() == manifest['runtime'], 'Runtime changed during batch')
    if any(row['status'] != 'completed' for row in rows):
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--analysis-freeze', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--check-only', action='store_true')
    args = parser.parse_args()
    ledger = Path(read(args.manifest)['canonical_ledger']).resolve(strict=True)
    with ledger.with_name(ledger.name+'.paired-launch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args, ledger)


if __name__ == '__main__':
    main()
