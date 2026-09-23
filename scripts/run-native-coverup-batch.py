#!/usr/bin/env python3
"""Frozen native CoverUp cases sharing one FIFO model and canonical campaign."""
from __future__ import annotations

import argparse
import asyncio
import fcntl
import importlib.util
import inspect
import json
import sys
import time
from collections import Counter
from hashlib import sha256
from pathlib import Path
from typing import Any


def sha(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def load_fair() -> Any:
    path = Path(__file__).with_name('run-fair-batch.py')
    spec = importlib.util.spec_from_file_location('native_fifo_adapter', path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_shape(manifest: dict[str, Any]) -> None:
    if manifest.get('schema_version') != 1 or manifest.get('scope') != 'development':
        raise ValueError('Require the declared development manifest')
    cases = manifest['cases']
    if len(cases) != 30 or len({c['run_id'] for c in cases}) != 30:
        raise ValueError('Require exactly thirty unique native cases')
    pairs = [(c['config']['project_root'], c['target_file'], c['repeat']) for c in cases]
    modules = {(p, m) for p, m, _ in pairs}
    if len(modules) != 6 or Counter(pairs) != Counter((p, m, r) for p, m in modules for r in range(5)):
        raise ValueError('Require fixed six modules times five repeats')
    if manifest['scheduling'] != {'concurrency': 4, 'rpm': 60, 'tpm': 200000,
                                  'policy': 'asyncio_lock_fifo_tpm_acquisition_v1'}:
        raise ValueError('Unexpected shared scheduling policy')
    if manifest['model'] != {'name': 'gpt-6-luna', 'reasoning': 'none', 'max_output_tokens': 2048}:
        raise ValueError('Unexpected native model configuration')
    output_root = Path(manifest['output_root'])
    if not output_root.is_absolute():
        raise ValueError('Require absolute output root')
    outputs = set()
    for case in cases:
        config = case['config']
        required = {'passes': 3, 'max_concurrency': 1, 'timeout': 1800,
                    'max_usd': .25, 'max_calls': 28, 'max_tokens': 250000}
        if any(config.get(k) != v for k, v in required.items()):
            raise ValueError('Native case differs from prospective caps/policy')
        if config['repeat'] != case['repeat'] or config['module_files'] != [case['target_file']]:
            raise ValueError('Case identity differs from native configuration')
        output = Path(case['output'])
        if output != output_root / case['run_id'] or output in outputs:
            raise ValueError('Native output identity collision')
        outputs.add(output)
        if output.exists():
            raise FileExistsError('Native cases cannot resume or overwrite existing outputs')


def validate_reference(case: dict[str, Any], result: dict[str, Any], evaluator: dict[str, Any],
                       project: dict[str, str]) -> None:
    config = result['config']
    if (result['run_id'] != case['adaptive_run_id'] or config['strategy'] != 'adaptive'
            or config['repeat'] != case['repeat'] or config['target_file'] != case['target_file']
            or config['project_root'] != case['config']['project_root']):
        raise ValueError('Reference result is not the declared matched V8 adaptive cell')
    if (result['fingerprints']['generator'] != evaluator
            or result['fingerprints']['environment'] != case['canonical_environment_fingerprint']
            or config['python'] != case['canonical_python'] or not project
            or case['target_file'] not in project or result['fingerprints']['project'] != project):
        raise ValueError('Reference source/evaluator/environment mismatch')
    for key, native_key in [('max_calls', 'max_calls'), ('max_tokens', 'max_tokens'),
                            ('max_usd', 'max_usd'), ('wall_seconds', 'timeout')]:
        if config[key] != case['config'][native_key]:
            raise ValueError('Reference budget differs from matched native ceiling')


async def run_cases(cases: list[dict[str, Any]], model: Any, config_type: Any,
                    runner: Any, write: Any, concurrency: int = 4) -> list[dict[str, Any]]:
    """One injected model for all workers; case failures stay in the fixed population."""
    semaphore = asyncio.Semaphore(concurrency)
    rows = [{'run_id': c['run_id'], 'status': 'queued'} for c in cases]

    async def run(index: int, case: dict[str, Any]) -> None:
        row = rows[index]
        try:
            async with semaphore:
                row.update(status='running', started_at=time.time())
                write(rows)
                config = dict(case['config'], module_files=tuple(case['config']['module_files']))
                result = await runner(config_type(**config), model, Path(case['output']))
                if result['run_id'] != case['run_id']:
                    raise ValueError('Native result identity changed')
                row.update(status='completed', native_completed=result['completed'],
                           stop_reason=result['stop_reason'])
        except asyncio.CancelledError:
            row.update(status='cancelled')
            raise
        except Exception as error:
            # Error classes are useful diagnostics without logging credentials or provider prose.
            row.update(status='failed', error_type=type(error).__name__)
        finally:
            row['finished_at'] = time.time()
            write(rows)

    await asyncio.gather(*(run(i, case) for i, case in enumerate(cases)))
    return rows


def launch(manifest_path: Path, receipt_path: Path, *, live: bool) -> None:
    manifest_path = manifest_path.resolve(strict=True)
    manifest = json.loads(manifest_path.read_text())
    validate_shape(manifest)
    if not live or manifest.get('dry_run_only') is not False:
        raise ValueError('Live launch requires an unguarded prospectively frozen manifest and --live')
    fair = load_fair()
    runtime = fair.validate_runtime(Path(manifest['runtime_path']), manifest['runtime_commit'])
    if any(n == 'adaptive_testgen' or n.startswith('adaptive_testgen.') for n in sys.modules):
        raise ValueError('Frozen runtime must be imported fresh')
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(runtime / 'src'))
    from adaptive_testgen.baselines.coverup import UPSTREAM_COMMIT, CoverUpConfig, run_coverup
    from adaptive_testgen.evaluation.finalize import environment_fingerprint
    from adaptive_testgen.generation.engine import code_provenance, project_hashes
    from adaptive_testgen.generation.models import OpenAIResponsesModel
    from adaptive_testgen.runtime.budget import BudgetLedger
    from adaptive_testgen.runtime.campaign import load_campaign
    from adaptive_testgen.runtime.storage import atomic_json
    from adaptive_testgen.schema import stable_hash

    if not Path(inspect.getfile(run_coverup)).resolve().is_relative_to(runtime / 'src'):
        raise ValueError('Native adapter imported outside frozen runtime')
    provenance = code_provenance()
    hashes: dict[str, dict[str, str]] = {}
    environments: dict[str, str] = {}
    for case in manifest['cases']:
        config = CoverUpConfig(**dict(case['config'], module_files=tuple(case['config']['module_files'])))
        config.validate()
        root = Path(config.project_root)
        if str(root) not in hashes:
            hashes[str(root)] = {str(p.relative_to(root)): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
        source = hashes[str(root)]
        if source != case['source_hashes']:
            raise ValueError('Prepared native source changed')
        identity = 'coverup-' + stable_hash({'config': case['config'], 'source': source, 'upstream': UPSTREAM_COMMIT})[:24]
        if identity != case['run_id']:
            raise ValueError('Declared native ID differs from adapter identity')
        if config.python not in environments:
            environments[config.python] = environment_fingerprint(config.python)
        if environments[config.python] != case['native_environment_fingerprint']:
            raise ValueError('Native environment changed after preflight')
        ref = case['adaptive_result']
        if sha(Path(ref['path'])) != ref['sha256']:
            raise ValueError('Reference V8 result changed')
        validate_reference(case, json.loads(Path(ref['path']).read_text()), manifest['evaluation_runtime'], project_hashes(root))
    proof = manifest['preflight']
    if sha(Path(proof['path'])) != proof['sha256']:
        raise ValueError('Native preflight receipt changed')
    preflight = json.loads(Path(proof['path']).read_text())
    if not preflight.get('passed') or preflight.get('ordered_run_ids') != [c['run_id'] for c in manifest['cases']]:
        raise ValueError('Preflight does not bind complete ordered native matrix')
    if (preflight.get('runtime') != provenance or preflight.get('cases_sha256') != stable_hash(manifest['cases'])
            or preflight.get('evaluation_runtime') != manifest['evaluation_runtime']):
        raise ValueError('Preflight runtime/source/environment matrix mismatch')
    campaign = Path(manifest['campaign']).resolve(strict=True)
    if sha(campaign) != manifest['campaign_sha256']:
        raise ValueError('Canonical campaign manifest changed')
    ledger = load_campaign(campaign)
    expected_ledger = Path(manifest['canonical_ledger'])
    if not expected_ledger.is_absolute() or ledger.path.resolve() != expected_ledger:
        raise ValueError('Campaign does not use the declared canonical ledger')
    if not ledger.path.is_file():
        raise ValueError('Canonical existing campaign ledger is required')
    lock_path = ledger.path.with_suffix('.native-batch.lock')
    with lock_path.open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        data = json.loads(ledger.path.read_text())
        totals = BudgetLedger.totals(data)
        if data['signature'] != ledger.signature or any(r['status'] == 'pending' for r in data['requests'].values()):
            raise ValueError('Campaign configuration changed or has pending requests')
        if (totals['actual_usd'] + totals['reserved_usd'] + 7.5 > ledger.limits['usd']
                or totals['calls'] + 840 > ledger.limits['calls']
                or totals['accounted_tokens'] + 7500000 > ledger.limits['tokens']):
            raise ValueError('Insufficient existing campaign headroom for declared ceilings')
        if any(c['run_id'] in data.get('runs', {}) for c in manifest['cases']):
            raise ValueError('Native IDs already registered; implicit native restart forbidden')
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt = {'runtime': provenance, 'manifest': str(manifest_path), 'manifest_sha256': sha(manifest_path),
                   'launcher_sha256': sha(Path(__file__)), 'fifo_sha256': sha(Path(__file__).with_name('run-fair-batch.py')),
                   'preflight': proof, 'campaign': str(campaign), 'campaign_sha256': sha(campaign),
                   'ledger': str(ledger.path), 'ledger_before_sha256': sha(ledger.path), 'ledger_before_totals': totals,
                   'ordered_run_ids': [c['run_id'] for c in manifest['cases']], 'native_environments': environments,
                   'started_at': time.time(), 'policy': manifest['scheduling'], 'model': manifest['model']}
        with receipt_path.open('x') as stream:
            json.dump(receipt, stream, indent=2)
        output = Path(manifest['output_root'])
        output.mkdir(parents=True, exist_ok=False)
        model = OpenAIResponsesModel(ledger, Path(manifest['api_audit_dir']), model='gpt-6-luna',
                                    reasoning='none', max_output_tokens=2048, concurrency=4, rpm=60, tpm=200000)
        model.tpm = fair.FIFOLimiter(model.tpm)
        rows = asyncio.run(run_cases(manifest['cases'], model, CoverUpConfig, run_coverup,
                                     lambda value: atomic_json(output / 'batch-progress.json', value)))
        atomic_json(output / 'batch-status.json', rows)
        if code_provenance() != provenance:
            raise ValueError('Frozen adapter changed during native batch')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    launch(args.manifest, args.receipt, live=args.live)


if __name__ == '__main__':
    main()
