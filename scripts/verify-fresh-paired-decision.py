#!/usr/bin/env python3
"""Recheck completed fresh validation evidence before permitting formal sealing."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def read(path: Path) -> Any:
    return json.loads(path.read_text())


def reference(path: Path) -> dict[str, str]:
    return {'path': str(path.resolve()), 'sha256': sha256(path.read_bytes()).hexdigest()}


def checked(ref: dict[str, str]) -> Any:
    path = Path(ref['path'])
    require(path.is_absolute() and reference(path) == ref, 'Changed referenced evidence')
    return read(path)


def verify_loaded_method(runtime: dict[str, Any]) -> None:
    for name, module in list(sys.modules.items()):
        if name == 'adaptive_testgen' or name.startswith('adaptive_testgen.'):
            stem = 'src/' + name.replace('.', '/')
            key = stem + '.py' if stem + '.py' in runtime['source_files'] else stem + '/__init__.py'
            filename = getattr(module, '__file__', None)
            require(key in runtime['source_files'] and isinstance(filename, str) and
                    sha256(Path(filename).read_bytes()).hexdigest() == runtime['source_files'][key],
                    'Loaded method module differs from frozen source: ' + name)


def recompute_branch(mixed: dict[str, Any], completion: dict[str, Any], destination: Path) -> None:
    runtime = Path(mixed['runtime_path'])
    adaptive = checked(mixed['adaptive_protocol'])
    report_root = Path(completion['branch_gate']['path']).parent
    command = [sys.executable, str(runtime / 'scripts/evaluate-adaptive-branch-gates.py'),
               '--design', mixed['design']['path'], '--protocol', mixed['adaptive_protocol']['path'],
               '--decomposition', str(report_root / 'branch-actual/decomposition.json'),
               '--results', adaptive['output_root'], '--ledger', completion['ledger']['path'],
               '--audit-dir', str(Path(mixed['canonical_ledger']).parent / 'api-calls'), '--output', str(destination)]
    with destination.with_suffix('.log').open('x') as log:
        subprocess.run(command, env=dict(os.environ, PYTHONPATH=str(runtime / 'src')),
                       stdout=log, stderr=subprocess.STDOUT, check=True)


def validate_summary(report: dict[str, Any], branch: dict[str, Any], design: dict[str, Any]) -> None:
    require(design['scope'] == report['scope'] == 'validation' and
            design['mode'] == report['reuse_scope'] == 'fresh_paired_validation', 'Fresh validation required')
    require(len(design['modules']) == 3 and design['repeat_ids'] == list(range(5)) and
            len(design['pairs']) == len(report['pairs']) == 15, 'Wrong fixed validation scope')
    fields = ('module_id', 'repeat', 'adaptive_run_id', 'native_run_id')
    expected = {tuple(p[k] for k in fields) for p in design['pairs']}
    actual = {tuple(p[k] for k in fields) for p in report['pairs']}
    require(len(expected) == 15 and actual == expected, 'Missing or changed validation pairs')
    require(report['evidence_status'] == 'complete' and report['adaptive_all_valid'] is True and
            report['decision'] == 'conservative_directional_pass' and not report['pending_request_ids'],
            'Validation evidence or coverage condition unresolved')
    for metric in ('line', 'branch'):
        bounds = report['bounds'][metric]['difference']
        require(bounds is not None and Fraction(*bounds[0]['fraction']) > 0,
                'Nonpositive conservative lower bound: ' + metric)
    require(branch['decision'] == branch['branch_gate'] == branch['attribution_gate'] == 'pass' and
            branch['evidence_hashes_verified'] is True and not branch['issues'] and
            branch['planned_runs'] == 15 and branch['fixed_module_denominator'] == 3 and
            branch['threshold'] == .1 and Fraction(*branch['macro_fraction']) >= Fraction(1, 10),
            'Original branch mechanism condition failed')
    require(branch['retention']['requested'] == branch['retention']['retained'] and
            report['mechanism']['passed'] is True and
            report['mechanism']['macro']['fraction'] == branch['macro_fraction'] and
            report['mechanism']['retention'] == branch['retention'], 'Requested branch evidence not retained')


def verify_receipt(receipt_path: Path) -> dict[str, Any]:
    """Rebuild coverage/usage from frozen raw evidence; no API or ledger writes."""
    receipt = read(Path(receipt_path))
    require(receipt['schema_version'] == 1, 'Unknown validation receipt schema')
    completion = checked(receipt['analysis_completion'])
    freeze = checked(completion['freeze'])
    for path, expected in freeze['files'].items():
        require(reference(Path(path))['sha256'] == expected, 'Changed validation freeze: ' + path)
    mixed = checked(freeze['mixed_manifest'])
    require(receipt['fresh_runtime'] == mixed['runtime'], 'Wrong method runtime')
    require(checked(completion['completion'])['exit_code'] == 0, 'Generation did not complete')
    report = checked(completion['comparison'])
    branch = checked(completion['branch_gate'])
    require(checked(receipt['recomputed_branch']) == branch, 'Recomputed branch gate differs')
    manifest = checked(completion['manifest'])
    design = checked(manifest['design'])
    validate_summary(report, branch, design)
    runtime = Path(mixed['runtime_path'])
    require(subprocess.check_output(['git', '-C', str(runtime), 'rev-parse', 'HEAD'], text=True).strip()
            == mixed['runtime_commit'] and not subprocess.check_output(
                ['git', '-C', str(runtime), 'status', '--porcelain'], text=True).strip(), 'Runtime changed')
    # Do not trust two equal self-declared gate files: recompute original context
    # metrics, sent-request attribution and the mechanism gate on every check.
    with TemporaryDirectory(prefix='fresh-branch-verification-') as temporary:
        destination = Path(temporary) / 'branch.json'
        recompute_branch(mixed, completion, destination)
        require(read(destination) == branch, 'Raw branch mechanism re-evaluation differs')
    sys.path.insert(0, str(runtime / 'src'))
    verify_loaded_method(mixed['runtime'])
    spec = importlib.util.spec_from_file_location('fresh_decision_comparison', runtime / 'scripts/compare-paired-coverage.py')
    assert spec and spec.loader
    compare = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compare)
    loaded_design, cells, adaptive, native, loaded_branch, _ = compare.load_inputs(manifest)
    from adaptive_testgen.evaluation.paired_bounds import evaluate_bounds
    verify_loaded_method(mixed['runtime'])
    recomputed = evaluate_bounds(loaded_design, cells, adaptive, native, loaded_branch)
    require(all(report[k] == v for k, v in recomputed.items()), 'Raw coverage re-evaluation differs')
    ledger = checked(completion['ledger'])
    live = read(Path(manifest['canonical_ledger']))
    ids = {**dict.fromkeys(adaptive, 'adaptive'), **dict.fromkeys(native, 'native')}
    def selected(data: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in data['requests'].items() if v['run_id'] in ids}
    # A later audited administrative limit change must not invalidate old measurements.
    # The formal launcher separately verifies the live signature, revision and headroom.
    require(selected(ledger) == selected(live), 'Validation requests changed in canonical ledger')
    usage, request_files = compare.legacy.usage_rows(ids, ledger, Path(manifest['canonical_ledger']).parent / 'api-calls')
    require(usage == report['usage'], 'Raw usage re-evaluation differs')
    files = dict(freeze['files']) | report['provenance'] | branch['provenance'] | request_files
    for ref in (receipt['analysis_completion'], completion['freeze'], completion['comparison'],
                completion['branch_gate'], receipt['recomputed_branch'], completion['manifest'],
                completion['ledger'], completion['completion']):
        checked(ref)
        files[ref['path']] = ref['sha256']
    for path, expected in files.items():
        require(reference(Path(path))['sha256'] == expected, 'Changed raw proof: ' + path)
    return {'passed': True, 'fresh_runtime': mixed['runtime'], 'evidence_files': files,
            'coverage_decision': recomputed['decision'], 'branch_decision': branch['decision'],
            'api_calls': 0, 'ledger_writes': 0}


def create(completion_path: Path, output: Path) -> dict[str, Any]:
    require(not output.exists(), 'Refuse output overwrite')
    completion = read(completion_path)
    freeze = checked(completion['freeze'])
    mixed = checked(freeze['mixed_manifest'])
    report, branch = checked(completion['comparison']), checked(completion['branch_gate'])
    validate_summary(report, branch, checked(mixed['design']))
    output.mkdir(parents=True)
    destination = output / 'branch-recomputed.json'
    recompute_branch(mixed, completion, destination)
    receipt = {'schema_version': 1, 'analysis_completion': reference(completion_path),
               'fresh_runtime': mixed['runtime'], 'recomputed_branch': reference(destination)}
    # Preserve the attempt even if further raw verification rejects it.
    attempt = output / 'attempt.json'
    attempt.write_text(json.dumps(receipt, indent=2) + '\n')
    verified = verify_receipt(attempt)
    result = receipt | verified
    with (output / 'decision.json').open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--analysis-completion', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    result = create(args.analysis_completion, args.output)
    print(json.dumps({'passed': result['passed'], 'evidence_files': len(result['evidence_files']), 'api_calls': 0}))


if __name__ == '__main__':
    main()
