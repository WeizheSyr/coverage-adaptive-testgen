#!/usr/bin/env python3
"""Verify and launch the fresh paired source-presentation ablation; no implicit resume."""
from __future__ import annotations

import argparse
import fcntl
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

_HELPER = Path(__file__).with_name('run-paired-adaptive.py')
_spec = importlib.util.spec_from_file_location('ablation_launch_common', _HELPER)
assert _spec and _spec.loader
_common = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_common)
read = _common.read
digest = _common.digest
file_hash = _common.file_hash
require = _common.require
verify_hashes = _common.verify_hashes
reference = _common.reference
validate_budget = _common.validate_budget


def validate_contract(protocol: dict[str, Any], preflight: dict[str, Any],
                      design: dict[str, Any], ids: list[str]) -> None:
    require(protocol.get('dry_run_only') is False and not protocol.get('launch_hold_reasons'),
            'Protocol remains guarded')
    require(protocol['scope'] == design['scope'] == 'development' and
            protocol['mode'] == design['mode'] == 'paired_source_presentation_ablation',
            'Wrong ablation scope')
    require(len(ids) == 60 and len(set(ids)) == 60 and ids == protocol['ordered_run_ids'],
            'Expected exactly 60 distinct ordered IDs')
    require(preflight.get('passed') is True and preflight['runtime'] == protocol['runtime'] and
            preflight['ordered_run_ids'] == ids and preflight['runs_sha256'] == digest(protocol['runs']),
            'Preflight does not cover this batch')
    require(protocol['model'] == {'name': 'gpt-6-luna', 'reasoning': 'none', 'max_output_tokens': 2048},
            'Model policy differs')
    schedule = protocol['scheduling']
    require(schedule['concurrency'] == 4 and schedule['rpm'] == 60 and schedule['tpm'] == 200000
            and schedule['policy'] == 'asyncio_lock_fifo_tpm_acquisition_v1'
            and schedule.get('from_start') is True, 'Unexpected scheduling')
    require(design['repeat_ids'] == list(range(5)) and len(design['modules']) == 6 and
            len(design['pairs']) == 30, 'Incomplete fixed module/repeat design')
    modules = {m['module_id']: m for m in design['modules']}
    require(len(modules) == 6, 'Duplicate modules')
    configs = dict(zip(ids, protocol['runs'], strict=True))
    seen: set[str] = set()
    cells: set[tuple[str, int]] = set()
    for pair in design['pairs']:
        module = modules[pair['module_id']]
        cell = (pair['module_id'], pair['repeat'])
        require(cell not in cells, 'Duplicate pair cell')
        cells.add(cell)
        left_id, right_id = pair['reconstruct_run_id'], pair['prompt_only_run_id']
        require(left_id != right_id and not {left_id, right_id} & seen, 'Repeated pair identity')
        seen.update((left_id, right_id))
        left, right = dict(configs[left_id]), dict(configs[right_id])
        require(left.pop('source_presentation', 'reconstruct') == 'reconstruct' and
                right.pop('source_presentation', None) == 'prompt_only', 'Wrong presentation arms')
        require(left == right, 'Pair differs beyond source_presentation')
        require(left['project_root'] == module['project_root'] and
                left['target_file'] == module['target_file'] and left['repeat'] == pair['repeat'],
                'Pair module or repeat mismatch')
    require(seen == set(ids) and cells == {(m, r) for m in modules for r in range(5)},
            'Incomplete pair population')
    required = {'strategy': 'adaptive', 'qualname': None, 'criterion_policy': 'branch_focus',
                'format_repair_policy': 'compact_on_truncation', 'model_identity': 'gpt-6-luna:none',
                'max_calls': 28, 'max_tokens': 250000, 'max_usd': .25, 'wall_seconds': 1800,
                'history': 'reset', 'dependencies': 'prefetch', 'support_policy': 'shared_full',
                'max_rounds': 20, 'max_stagnation': 5}
    defaults = {'backend': 'bubblewrap', 'max_format_repairs': 2, 'max_tool_rounds': 4,
                'stability_repeats': 2, 'timeout': 30.0, 'initial_tests': None,
                'compression': None, 'compression_runtime': None, 'history_seed': None,
                'intervention': None}
    require(all(all(c.get(k) == v for k, v in required.items()) and
                all(c.get(k, v) == v for k, v in defaults.items()) for c in protocol['runs']),
            'Fixed generation, budget or measurement policy differs')


def run(args: argparse.Namespace, locked_ledger: Path) -> None:
    path = args.protocol.resolve(strict=True)
    protocol = read(path)
    freeze = read(args.analysis_freeze)
    verify_hashes(freeze['files'])
    for bound in (path, Path(__file__).resolve(), _HELPER.resolve(),
                  Path(__file__).with_name('run-fair-batch.py').resolve()):
        require(freeze['files'].get(str(bound)) == file_hash(bound), 'Launch input absent from freeze')
    require(not any(name == 'adaptive_testgen' or name.startswith('adaptive_testgen.')
                    for name in sys.modules), 'Frozen package must be imported fresh')
    runtime = Path(protocol['runtime_path'])
    helper = Path(__file__).with_name('run-fair-batch.py')
    spec = importlib.util.spec_from_file_location('ablation_fifo_helper', helper)
    assert spec and spec.loader
    fair = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fair)
    fair.validate_runtime(runtime, protocol['runtime_commit'])
    sys.path.insert(0, str(runtime/'src'))
    from adaptive_testgen.generation.engine import (
        RunConfig,
        code_provenance,
        config_dict,
        project_hashes,
    )
    from adaptive_testgen.runtime.formal import environment_fingerprint
    require(code_provenance() == protocol['runtime'], 'Candidate source provenance changed')
    ids = [digest(config_dict(RunConfig(**c)))[:24] for c in protocol['runs']]
    proof = reference(protocol['preflight'])
    design = reference(protocol['design'])
    require(freeze['files'].get(str(Path(protocol['design']['path']).resolve())) ==
            protocol['design']['sha256'], 'Design absent from freeze')
    verify_hashes(proof['evidence_hashes'])
    validate_contract(protocol, proof, design, ids)
    projects = {c['project_root'] for c in protocol['runs']}
    environments = {c['python'] for c in protocol['runs']}
    require(set(proof['projects']) == projects and set(proof['environments']) == environments,
            'Preflight source/environment inventory incomplete')
    require(all(project_hashes(Path(p)) == proof['projects'][p] for p in projects),
            'Original project changed after preflight')
    require(all(environment_fingerprint(p) == proof['environments'][p] for p in environments),
            'Environment changed after preflight')
    for module in design['modules']:
        require(proof['projects'][module['project_root']] == module['source_inventory'],
                'Design original source inventory differs')
        require(proof['environments'][module['canonical_python']] ==
                module['canonical_environment_fingerprint'], 'Design environment differs')
        require(file_hash(Path(module['project_root'])/module['target_file']) ==
                module['source_sha256'], 'Design target source changed')
    require(freeze['files'].get(str(Path(protocol['preflight']['path']).resolve())) ==
            protocol['preflight']['sha256'], 'Preflight absent from freeze')
    campaign_path = Path(protocol['campaign']).resolve(strict=True)
    require(Path(protocol['campaign_ref']['path']).resolve() == campaign_path and
            freeze['files'].get(str(campaign_path)) == protocol['campaign_ref']['sha256'],
            'Campaign not bound to prospective freeze')
    campaign = reference(protocol['campaign_ref'])
    ledger_path = (campaign_path.parent/campaign['ledger']).resolve(strict=True)
    require(ledger_path == Path(protocol['canonical_ledger']).resolve(strict=True) == locked_ledger,
            'Different canonical ledger')
    ledger = read(ledger_path)
    totals = validate_budget(campaign, ledger, protocol['runs'], ids, time.time())
    output = Path(protocol['output_root'])
    require(output.is_absolute() and not output.exists(), 'Fresh output path required')
    require(not (args.receipt_dir/'receipt.json').exists(), 'Launch already recorded')
    if args.check_only:
        print(json.dumps({'passed': True, 'runs': len(ids), 'api_calls': 0, 'totals': totals}))
        return
    args.receipt_dir.mkdir(parents=True, exist_ok=True)
    receipt = {'schema_version': 1, 'runtime': protocol['runtime'], 'manifest': str(path),
               'manifest_sha256': file_hash(path), 'ordered_run_ids': ids, 'ledger': str(ledger_path),
               'analysis_freeze': {'path': str(args.analysis_freeze.resolve()),
                                   'sha256': file_hash(args.analysis_freeze)},
               'design': protocol['design'], 'mode': protocol['mode'],
               'preflight': protocol['preflight'], 'prelaunch_ledger_sha256': file_hash(ledger_path), 'prelaunch_totals': totals,
               'started_at': time.time(), 'concurrency': 4, 'fifo_from_start': True}
    with (args.receipt_dir/'receipt.json').open('x') as stream:
        json.dump(receipt, stream, indent=2)
        stream.write('\n')
    command = [sys.executable, str(helper), '--runtime', str(runtime),
               '--expected-commit', protocol['runtime_commit'], '--receipt',
               str(args.receipt_dir/'fifo-receipt.json'), '--', 'batch', str(path),
               '--output', str(output), '--live', '--campaign', str(campaign_path),
               '--ledger', str(ledger_path), '--concurrency', '4']
    result = subprocess.run(command, env=dict(os.environ, PYTHONPATH=str(runtime/'src')), check=False)
    with (args.receipt_dir/'completed.json').open('x') as stream:
        json.dump({'exit_code': result.returncode, 'finished_at': time.time(), 'command': command}, stream, indent=2)
    raise SystemExit(result.returncode)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--analysis-freeze', type=Path, required=True)
    parser.add_argument('--receipt-dir', type=Path, required=True)
    parser.add_argument('--check-only', action='store_true')
    args = parser.parse_args()
    protocol = read(args.protocol)
    ledger = Path(protocol['canonical_ledger']).resolve(strict=True)
    # This lock spans the freshness check, registration and entire child batch.
    with ledger.with_name(ledger.name+'.paired-launch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args, ledger)


if __name__ == '__main__':
    main()
