#!/usr/bin/env python3
"""Launch a fresh adaptive candidate after checking its prospective evidence freeze."""
from __future__ import annotations

import argparse
import fcntl
import importlib.util
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from typing import Any


def read(path: Path) -> dict[str, Any]:
    return dict(json.loads(path.read_text()))


def digest(value: Any) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify_hashes(files: dict[str, str]) -> None:
    require(bool(files), 'Missing evidence hashes')
    for name, expected in files.items():
        require(file_hash(Path(name)) == expected, 'Changed evidence: '+name)


def reference(ref: dict[str, str]) -> dict[str, Any]:
    path = Path(ref['path']).resolve(strict=True)
    require(file_hash(path) == ref['sha256'], 'Changed reference: '+str(path))
    return read(path)


def validate_contract(protocol: dict[str, Any], preflight: dict[str, Any],
                      design: dict[str, Any], ids: list[str]) -> None:
    require(protocol.get('dry_run_only') is False and not protocol.get('launch_hold_reasons'),
            'Protocol remains guarded')
    require(protocol['scope'] == design['scope'] == 'development' and
            protocol['mode'] == design['mode'] == 'development_known_native_baseline',
            'Only declared development reuse is supported')
    require(ids == protocol['ordered_run_ids'] and len(ids) == len(set(ids)) and
            set(ids) == {p['adaptive_run_id'] for p in design['pairs']}, 'Candidate IDs differ')
    require(preflight.get('passed') is True and preflight['runtime'] == protocol['runtime'] and
            preflight['ordered_run_ids'] == ids and
            preflight['runs_sha256'] == digest(protocol['runs']), 'Preflight does not cover this batch')
    require(protocol['model'] == {'name': 'gpt-6-luna', 'reasoning': 'none', 'max_output_tokens': 2048},
            'Model policy differs')
    schedule = protocol['scheduling']
    require(schedule['concurrency'] == 4 and schedule['rpm'] == 60 and schedule['tpm'] == 200000
            and schedule['policy'] == 'asyncio_lock_fifo_tpm_acquisition_v1', 'Unexpected scheduling')
    require(all(c['strategy'] == 'adaptive' and c.get('qualname') is None
                and c['criterion_policy'] == 'branch_focus'
                and c['format_repair_policy'] == 'compact_on_truncation'
                and c['model_identity'] == 'gpt-6-luna:none'
                and c.get('backend', 'bubblewrap') == 'bubblewrap' for c in protocol['runs']),
            'Unexpected candidate configuration')
    required = {'max_calls': 28, 'max_tokens': 250000, 'max_usd': .25, 'wall_seconds': 1800,
                'history': 'reset', 'dependencies': 'prefetch', 'support_policy': 'shared_full',
                'max_rounds': 20, 'max_stagnation': 5}
    defaults = {'max_format_repairs': 2, 'max_tool_rounds': 4, 'stability_repeats': 2, 'timeout': 30.0,
                'initial_tests': None, 'compression': None, 'compression_runtime': None,
                'history_seed': None, 'intervention': None}
    require(all(all(c.get(k) == value for k, value in required.items()) and
                all(c.get(k, value) == value for k, value in defaults.items()) for c in protocol['runs']),
            'Fixed candidate budget or generation/measurement policy differs')


def validate_budget(campaign: dict[str, Any], ledger: dict[str, Any],
                    configs: list[dict[str, Any]], ids: list[str], now: float) -> dict[str, Any]:
    from adaptive_testgen.runtime.budget import BudgetLedger, Prices
    require(campaign['model'] == 'gpt-6-luna' and 0 < campaign['max_usd'] <= 200,
            'Campaign exceeds authorization')
    require(ledger['limits'] == {'usd': campaign['max_usd'], 'calls': campaign['max_calls'],
                                'tokens': campaign['max_tokens'], 'wall_seconds': campaign['wall_seconds']},
            'Campaign and existing ledger differ')
    require(ledger['prices'] == asdict(Prices(model=campaign['model'])) and
            ledger['signature'] == digest({'limits': ledger['limits'], 'prices': ledger['prices']}),
            'Ledger prices/signature differ from frozen campaign implementation')
    require(not set(ids) & set(ledger['runs']), 'Candidate run already registered; fresh launch only')
    require(all(r['status'] != 'pending' for r in ledger['requests'].values()), 'Pending campaign requests')
    require(not any(r['run_id'] in ids for r in ledger['requests'].values()), 'Candidate already has API usage')
    totals = BudgetLedger.totals(ledger)
    for field, used, limit in (
        ('max_calls', totals['calls'], campaign['max_calls']),
        ('max_tokens', totals['accounted_tokens'], campaign['max_tokens']),
        ('max_usd', totals['actual_usd']+totals['reserved_usd'], campaign['max_usd']),
    ):
        require(used+sum(c[field] for c in configs) <= limit, 'Insufficient campaign headroom: '+field)
    require(now-ledger['started_at']+sum(c['wall_seconds'] for c in configs) <= campaign['wall_seconds'],
            'Insufficient campaign wall budget')
    return totals


def run(args: argparse.Namespace, locked_ledger: Path) -> None:
    path = args.protocol.resolve(strict=True)
    protocol = read(path)
    freeze = read(args.analysis_freeze)
    verify_hashes(freeze['files'])
    for bound in (path, Path(__file__).resolve(), Path(__file__).with_name('run-fair-batch.py').resolve()):
        require(freeze['files'].get(str(bound)) == file_hash(bound), 'Launch input absent from freeze')
    require(not any(name == 'adaptive_testgen' or name.startswith('adaptive_testgen.')
                    for name in sys.modules), 'Frozen package must be imported fresh')
    runtime = Path(protocol['runtime_path'])
    helper = Path(__file__).with_name('run-fair-batch.py')
    spec = importlib.util.spec_from_file_location('paired_fifo_helper', helper)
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
    for name in ('native_protocol', 'native_launch_receipt', 'canonical_replay_receipt'):
        reference(protocol[name])
    verify_hashes({protocol['comparison_policy']['path']: protocol['comparison_policy']['sha256']})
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
               'prelaunch_ledger_sha256': file_hash(ledger_path), 'prelaunch_totals': totals,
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
