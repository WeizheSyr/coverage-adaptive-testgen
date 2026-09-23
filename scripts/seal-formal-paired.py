#!/usr/bin/env python3
"""Construct a formal648 seal only after actual offline implementation and launch checks."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


def helper(name: str) -> Any:
    spec = importlib.util.spec_from_file_location('seal_'+name.replace('-', '_'),
                                                Path(__file__).with_name(name+'.py'))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


launcher = helper('run-formal-paired')
require, read, reference, sha = launcher.require, launcher.read, launcher.reference, launcher.file_hash


def ref(path: Path) -> dict[str, str]:
    return {'path': str(path.resolve()), 'sha256': sha(path)}


def write(path: Path, value: Any) -> None:
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def add_ref(files: dict[str, str], value: dict[str, str], *, decode: bool = True) -> Any:
    path = str(Path(value['path']).resolve(strict=True))
    require(path not in files or files[path] == value['sha256'], 'Conflicting evidence hash')
    require(sha(Path(path)) == value['sha256'], 'Evidence hash changed')
    files[path] = value['sha256']
    return reference(value) if decode else None


def build_provisional(spec: dict[str, Any], verification: dict[str, str]) -> dict[str, Any]:
    require(spec['schema_version'] == 1 and spec['scope'] == 'formal648_seal_inputs', 'Wrong sealing input scope')
    files = dict(spec['files'])
    launcher.common.verify_hashes(files)
    manifest = add_ref(files, spec['manifest'])
    expected = add_ref(files, manifest['expected'])
    proof = add_ref(files, spec['preflight'])
    require(proof.get('passed') is True and proof['runtime'] == manifest['runtime'] and
            proof['expected_sha256'] == manifest['expected']['sha256'], 'Incomplete/mismatched preflight')
    add_ref(files, spec['validation_decision'])
    bundle = add_ref(files, spec['analysis_bundle'])
    receipt = add_ref(files, verification)
    require(receipt['status'] == 'implementation_verified' and receipt['bundle'] == spec['analysis_bundle'] and
            receipt['runtime'] == manifest['runtime'] == bundle['runtime'] and
            receipt['exit_code'] == receipt['api_calls'] == receipt['ledger_writes'] == 0 and
            receipt['formal_outcomes_verified'] is False, 'Wrong analysis implementation verification')
    add_ref(files, receipt['log'], decode=False)
    add_ref(files, receipt['junit'], decode=False)
    runtime = Path(manifest['runtime_path']).resolve()
    for name, value in bundle['files'].items():
        path = runtime/name
        require(path.resolve().is_relative_to(runtime) and sha(path) == value, 'Analysis inventory escaped or changed')
        files[str(path.resolve())] = value
    protocol = spec['analysis_protocol']
    require(sha(Path(protocol['path'])) == protocol['sha256'], 'Analysis protocol changed')
    files[str(Path(protocol['path']).resolve())] = protocol['sha256']
    require(str(Path(manifest['canonical_ledger']).resolve()) not in files,
            'Live ledger must not be an immutable seal input')
    seal = {'schema_version': 1, 'status': 'sealed', 'verification_only': True,
            'manifest': spec['manifest'], 'runtime': manifest['runtime'], 'preflight': spec['preflight'],
            'validation_decision': spec['validation_decision'], 'analysis_bundle': spec['analysis_bundle'],
            'analysis_verification': verification, 'analysis_protocol': protocol, 'files': files}
    launcher.validate_manifest(manifest, seal, expected)
    return seal


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), 'Refuse sealing attempt overwrite')
    spec = read(args.spec)
    manifest = reference(spec['manifest'])
    runtime = Path(manifest['runtime_path']).resolve(strict=True)
    require(Path(__file__).resolve() == runtime/'scripts/seal-formal-paired.py', 'Use final frozen sealer runtime')
    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output/'attempt.json', {'spec': ref(args.spec), 'api_calls': 0, 'ledger_writes': 0})
    env = dict(os.environ, PYTHONPATH=str(runtime/'src'))
    verify_command = [sys.executable, str(runtime/'scripts/verify-formal-analysis-bundle.py'),
                      '--bundle', spec['analysis_bundle']['path'], '--output', str(args.output.resolve()/'implementation')]
    with (args.output/'implementation.log').open('xb') as log:
        subprocess.run(verify_command, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    verification = ref(args.output/'implementation/receipt.json')
    provisional = build_provisional(spec, verification)
    write(args.output/'provisional-seal.json', provisional)
    command = [sys.executable, str(runtime/'scripts/run-formal-paired.py'), '--seal',
               str((args.output/'provisional-seal.json').resolve()), '--receipt',
               str((args.output/'generation-receipt.json').resolve()), '--check-only']
    with (args.output/'launch-check.log').open('xb') as log:
        subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    require(ref(args.spec) == read(args.output/'attempt.json')['spec'], 'Sealing inputs changed')
    launcher.common.verify_hashes(provisional['files'])
    # A failed check leaves only a generation-disabled provisional seal.
    final = dict(provisional, verification_only=False, sealing_evidence={
        'attempt': ref(args.output/'attempt.json'), 'launch_check': ref(args.output/'launch-check.log'),
        'provisional': ref(args.output/'provisional-seal.json')})
    for value in final['sealing_evidence'].values():
        final['files'][value['path']] = value['sha256']
    write(args.output/'seal.json', final)
    print(json.dumps({'status': 'sealed_not_launched', 'seal': ref(args.output/'seal.json'),
                      'api_calls': 0, 'ledger_writes': 0}))


if __name__ == '__main__':
    main()
