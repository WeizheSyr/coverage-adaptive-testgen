"""Guarded serial dispatch across engine/native tracks; validation never creates a client."""
from __future__ import annotations

import fcntl
import json
import subprocess
import time
from collections.abc import Callable
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from typing import Any

from adaptive_testgen.baselines.coverup import UPSTREAM_COMMIT, CoverUpConfig, run_coverup
from adaptive_testgen.generation.engine import (
    GenerationRun,
    RunConfig,
    code_provenance,
    config_dict,
    project_hashes,
)
from adaptive_testgen.generation.models import OpenAIResponsesModel
from adaptive_testgen.runtime.budget import Prices
from adaptive_testgen.runtime.campaign import load_campaign
from adaptive_testgen.runtime.storage import atomic_json
from adaptive_testgen.schema import stable_hash


def read(path: Path) -> Any:
    return json.loads(path.read_text())


def file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def environment_fingerprint(python: str) -> str:
    """Read the same installed-environment identity used by GenerationRun."""
    pip = subprocess.run([python, '-m', 'pip', 'freeze', '--all'], capture_output=True,
                         text=True, check=True, timeout=60).stdout.splitlines()
    version = subprocess.run([python, '-c', 'import sys,platform; print(sys.version); print(platform.platform())'],
                             capture_output=True, text=True, check=True, timeout=30).stdout
    meta = Path(python).resolve().parent.parent / 'conda-meta'
    return stable_hash({'pip': pip, 'python': version,
                        'conda': {p.name: file_hash(p) for p in sorted(meta.glob('*.json'))}})


def validate(manifest: dict[str, Any], campaign: Path, *,
             environment_reader: Callable[[str], str] = environment_fingerprint,
             runtime_reader: Callable[[], dict[str, Any]] = code_provenance) -> dict[str, Any]:
    """Fail closed before output/model mutation; no secret or ledger writes."""
    for flag in ['dry_run_only', 'method_lock_required', 'protocol_finalization_required']:
        if manifest.get(flag) is not False:
            raise ValueError(f'Formal freeze incomplete: {flag}')
    freeze_ref = manifest['freeze_receipt']
    freeze_path = Path(freeze_ref['path'])
    if file_hash(freeze_path) != freeze_ref['sha256']:
        raise ValueError('External freeze receipt changed')
    freeze = read(freeze_path)
    if 'evidence_files' in freeze:
        evidence = freeze['evidence_files']
        if not isinstance(evidence, dict) or not evidence:
            raise ValueError('Freeze evidence_files must be a nonempty mapping')
        for path, expected in evidence.items():
            if not isinstance(path, str) or not isinstance(expected, str) or file_hash(Path(path)) != expected:
                raise ValueError('Frozen analysis/protocol evidence changed')
    if not campaign.is_absolute() or campaign.resolve() != Path(manifest['campaign']).resolve():
        raise ValueError('Canonical campaign path mismatch')
    if file_hash(campaign) != freeze['campaign_sha256']:
        raise ValueError('Canonical campaign changed')
    config = read(campaign)
    if config['model'] != 'gpt-6-luna' or not 0 < config['max_usd'] <= 200:
        raise ValueError('Campaign exceeds authorization')
    limits = {'usd': config['max_usd'], 'calls': config['max_calls'],
              'tokens': config['max_tokens'], 'wall_seconds': config['wall_seconds']}
    if any(not 0 < limits[k] <= cap for k, cap in
           {'calls': 10000, 'tokens': 100000000, 'wall_seconds': 2592000}.items()):
        raise ValueError('Campaign bounds exceed authorized capacity')
    ledger_path = (campaign.parent / config['ledger']).resolve(strict=True)
    if str(ledger_path) != freeze['ledger_path']:
        raise ValueError('Different ledger forbidden')
    ledger = read(ledger_path)
    if ledger['limits'] != limits or limits != freeze['ledger_limits'] or ledger['prices'] != freeze['prices']:
        raise ValueError('Ledger limits or prices changed')
    if ledger['prices'] != asdict(Prices(model=config['model'])):
        raise ValueError('Runtime pricing differs from canonical ledger')
    if freeze['model'] != {'model': 'gpt-6-luna', 'reasoning': 'none', 'max_output_tokens': 2048, 'generation': {'temperature': 0}, 'format_repair': {'temperature': 0.7, 'top_p': 0.95}, 'store': False, 'concurrency': 1, 'tpm': 200000, 'retries': 2}:
        raise ValueError('Unsupported frozen model settings')
    if ledger['signature'] != stable_hash({'limits': limits, 'prices': ledger['prices']}):
        raise ValueError('Ledger signature invalid')
    runtime = runtime_reader()
    if runtime.get('dirty') or runtime['commit'] != freeze['runtime']['commit'] or runtime['source_files'] != freeze['runtime']['source_files']:
        raise ValueError('Runtime is not the clean frozen implementation')
    rows = manifest['runs']
    if len(rows) != manifest['expected_run_count'] or len({r['run_id'] for r in rows}) != len(rows):
        raise ValueError('Expected matrix count/identity mismatch')
    if stable_hash(rows) != freeze['matrix_sha256']:
        raise ValueError('Expected matrix/order changed')
    projects: dict[str, dict[str, str]] = {}
    environments: dict[str, str] = {}
    native_hashes: dict[str, dict[str, str]] = {}
    for row in rows:
        values = row['config']
        root = Path(values['project_root']).resolve(strict=True)
        if str(root) not in projects:
            projects[str(root)] = project_hashes(root)
            if projects[str(root)] != freeze['projects'][str(root)]:
                raise ValueError('Prepared project source changed')
        python = values['python']
        if python not in environments:
            environments[python] = environment_reader(python)
            if environments[python] != freeze['environments'][python]:
                raise ValueError('Installed environment changed')
        receipt_info = freeze['preflights'][row['run_id']]
        receipt_path = Path(receipt_info['path'])
        if file_hash(receipt_path) != receipt_info['sha256']:
            raise ValueError('Preflight receipt changed')
        receipt = read(receipt_path)
        if (receipt.get('passed') is not True or receipt.get('runner_kind') != row['runner_kind']
                or receipt.get('target_id') != row['target_id']
                or receipt.get('environment_fingerprint') != environments[python]
                or receipt.get('project_fingerprint') != stable_hash(projects[str(root)])
                or receipt.get('runtime_commit') != runtime['commit']):
            raise ValueError('Preflight does not attest this source/environment/runner')
        if not receipt.get('evidence_files'):
            raise ValueError('Preflight requires original validation evidence')
        for path, expected in receipt['evidence_files'].items():
            if file_hash(Path(path)) != expected:
                raise ValueError('Preflight underlying evidence changed')
        if row['runner_kind'] == 'engine':
            run_config = RunConfig(**values)
            run_config.validate()
            if (run_config.qualname is not None or run_config.backend != 'bubblewrap'
                    or run_config.model_identity != 'gpt-6-luna:none'
                    or not (root / run_config.target_file).resolve().is_relative_to(root)):
                raise ValueError('Formal engine scope/model/sandbox mismatch')
            rid = stable_hash(config_dict(run_config))[:24]
        elif row['runner_kind'] == 'native_coverup':
            values = {**values, 'module_files': tuple(values.get('module_files', []))}
            native = CoverUpConfig(**values)
            native.validate()
            hashes = native_hashes.setdefault(str(root), {str(p.relative_to(root)): file_hash(p)
                                                         for p in sorted(root.rglob('*')) if p.is_file()})
            if hashes != row['native_project_files']:
                raise ValueError('Native project identity changed')
            if not native.source_receipt or file_hash(Path(native.source_receipt)) != freeze['native_receipt_sha256']:
                raise ValueError('Native upstream receipt changed')
            if read(Path(native.source_receipt))['commit'] != UPSTREAM_COMMIT:
                raise ValueError('Native upstream commit mismatch')
            rid = 'coverup-' + stable_hash({'config': asdict(native), 'source': hashes, 'upstream': UPSTREAM_COMMIT})[:24]
        else:
            raise ValueError('Unsupported runner kind')
        wall = values.get('wall_seconds', values.get('timeout'))
        if wall is None or not 0 < wall <= limits['wall_seconds']:
            raise ValueError('Invalid per-run wall limit')
        if rid != row['run_id']:
            raise ValueError('Original run ID mismatch')
        if any(values[key] > limits[limit] or values[key] <= 0
               for key, limit in [('max_usd', 'usd'), ('max_calls', 'calls'), ('max_tokens', 'tokens')]):
            raise ValueError('Per-run cap exceeds campaign')
    requests = list(ledger['requests'].values())
    used_usd = sum(r.get('actual_usd', 0) for r in requests) + sum(r['reserved_usd'] for r in requests if r['status'] in {'unknown', 'pending'})
    used_tokens = sum(r.get('actual_tokens', r['reserved_tokens']) for r in requests)
    headroom = {'usd': limits['usd'] - used_usd, 'calls': limits['calls'] - len(requests),
                'tokens': limits['tokens'] - used_tokens,
                'wall_seconds': limits['wall_seconds'] - (time.time() - ledger['started_at'])}
    if min(headroom.values()) <= 0:
        raise ValueError('Canonical campaign capacity exhausted')
    remaining_ceiling = {'usd': 0.0, 'calls': 0.0, 'tokens': 0.0}
    for row in rows:
        own = [r for r in requests if r['run_id'] == row['run_id']]
        spent = {'usd': sum(r.get('actual_usd', 0) for r in own) + sum(r['reserved_usd'] for r in own if r['status'] in {'pending', 'unknown'}),
                 'calls': len(own), 'tokens': sum(r.get('actual_tokens', r['reserved_tokens']) for r in own)}
        for key, config_key in [('usd', 'max_usd'), ('calls', 'max_calls'), ('tokens', 'max_tokens')]:
            remaining_ceiling[key] += max(0, row['config'][config_key] - spent[key])
    if any(remaining_ceiling[k] > headroom[k] + 1e-9 for k in remaining_ceiling):
        raise ValueError('Remaining matrix worst-case caps exceed canonical headroom')
    return {'expected_count': len(rows), 'headroom': headroom, 'remaining_matrix_ceiling': remaining_ceiling,
            'ledger_path': str(ledger_path),
            'note': 'Conservative snapshot, not a reservation of the batch; another process can spend headroom. Terminal unused caps remain included until a separately frozen continuation manifest excludes those cells; every request remains ledger guarded.'}


def make_model(campaign: Path, audit_dir: Path) -> OpenAIResponsesModel:
    return OpenAIResponsesModel(load_campaign(campaign), audit_dir, concurrency=1)


async def _dispatch_validated(manifest: dict[str, Any], campaign: Path, output: Path, *,
                   validator: Callable[..., dict[str, Any]] = validate,
                   model_factory: Callable[..., Any] = make_model,
                   engine_factory: Callable[..., Any] = GenerationRun,
                   native_runner: Callable[..., Any] = run_coverup) -> dict[str, Any]:
    validation = validator(manifest, campaign)
    # Independent guard even with injected validation adapters.
    if any(manifest.get(k) is not False for k in ['dry_run_only', 'method_lock_required', 'protocol_finalization_required']):
        raise ValueError('Formal draft is not launchable')
    output = output.resolve()
    for row in manifest['runs']:
        if output.is_relative_to(Path(row['config']['project_root']).resolve()):
            raise ValueError('Output must be outside every prepared SUT')
    identity = stable_hash(manifest)
    status_path = output / 'batch-status.json'
    previous = read(status_path) if status_path.exists() else None
    if previous and previous['manifest_sha256'] != identity:
        raise ValueError('Existing batch belongs to a different frozen manifest')
    # No native restart: any incomplete native directory is a retained failure.
    output.mkdir(parents=True, exist_ok=True)
    model = model_factory(campaign, campaign.parent.parent / 'artifacts/api-calls')
    status: dict[str, Any] = {'manifest_sha256': identity, 'validation': validation, 'complete': False, 'tasks': [], 'previous_attempts': ([previous] if previous else [])}
    atomic_json(status_path, status)
    for row in manifest['runs']:
        destination = output / row['run_id']
        task = {'run_id': row['run_id'], 'runner_kind': row['runner_kind'], 'status': 'running'}
        status['tasks'].append(task)
        atomic_json(status_path, status)
        try:
            if row['runner_kind'] == 'engine':
                result = await engine_factory(RunConfig(**row['config']), model, destination).run()
            else:
                dispatch_receipt = output / (row['run_id'] + '.dispatch.json')
                existing = destination / 'adaptation-result.json'
                if destination.exists() and any(destination.iterdir()):
                    if not existing.exists():
                        raise ValueError('Incomplete native output: automatic resend forbidden')
                    if not dispatch_receipt.exists() or read(dispatch_receipt) != {'manifest_sha256': identity, 'run_id': row['run_id']}:
                        raise ValueError('Native artifact lacks matching frozen dispatch provenance')
                    result = read(existing)
                    if (result.get('run_id') != row['run_id'] or stable_hash(result.get('config')) != stable_hash(row['config'])
                            or result.get('source_hashes') != row['native_project_files']
                            or result.get('upstream_commit') != UPSTREAM_COMMIT):
                        raise ValueError('Existing native terminal artifact identity mismatch')
                    task['reused_terminal_native'] = True
                else:
                    atomic_json(dispatch_receipt, {'manifest_sha256': identity, 'run_id': row['run_id']})
                    config = {**row['config'], 'module_files': tuple(row['config'].get('module_files', []))}
                    result = await native_runner(CoverUpConfig(**config), model, destination)
            if result.get('run_id') != row['run_id']:
                raise ValueError('Runner returned unexpected run ID')
            task.update(status='terminal', artifact=('adaptation-result.json' if row['runner_kind'] == 'native_coverup' else 'result.json'))
        except Exception as error:
            task.update(status='failed', error_type=type(error).__name__, error=str(error))
        atomic_json(status_path, status)
    status['complete'] = True
    atomic_json(status_path, status)
    return status


async def dispatch(manifest: dict[str, Any], campaign: Path, output: Path, **kwargs: Any) -> dict[str, Any]:
    """Validate first, then hold a nonblocking exclusive batch lock across all runners."""
    validator = kwargs.pop('validator', validate)
    validation = validator(manifest, campaign)
    if any(manifest.get(k) is not False for k in ['dry_run_only', 'method_lock_required', 'protocol_finalization_required']):
        raise ValueError('Formal draft is not launchable')
    if any(output.resolve().is_relative_to(Path(r['config']['project_root']).resolve()) for r in manifest['runs']):
        raise ValueError('Output must be outside every prepared SUT')
    canonical = read(campaign)
    ledger_path = (campaign.parent / canonical['ledger']).resolve(strict=True)
    registry_path = ledger_path.with_suffix('.formal-bindings.json')
    lock_path = ledger_path.with_suffix('.formal-dispatch.lock')
    # One canonical lock spans the batch, regardless of requested output root.
    # Persistent bindings also reject sequential duplicate runs into another root.
    with lock_path.open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            registry: dict[str, Any] = read(registry_path) if registry_path.exists() else {'ledger_path': str(ledger_path), 'runs': {}}
            if registry['ledger_path'] != str(ledger_path):
                raise ValueError('Formal ownership registry ledger mismatch')
            for row in manifest['runs']:
                binding = {'output': str(output.resolve() / row['run_id']), 'config_sha256': stable_hash(row['config'])}
                old = registry['runs'].get(row['run_id'])
                if old is not None and old != binding:
                    raise ValueError('Run ID already bound to another formal output/configuration')
            for row in manifest['runs']:
                registry['runs'][row['run_id']] = {
                    'output': str(output.resolve() / row['run_id']), 'config_sha256': stable_hash(row['config'])}
            atomic_json(registry_path, registry)
            output.mkdir(parents=True, exist_ok=True)
            return await _dispatch_validated(manifest, campaign, output, validator=lambda *args: validation, **kwargs)
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
