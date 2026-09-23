#!/usr/bin/env python3
"""Offline external formal freeze assembly; validation does not dispatch or spend."""
from __future__ import annotations

import argparse
import copy
import json
from hashlib import sha256
from pathlib import Path
from typing import Any

from adaptive_testgen.generation.engine import RunConfig, code_provenance
from adaptive_testgen.runtime.formal import validate
from adaptive_testgen.schema import stable_hash

METHOD_COMMIT = '91845ac215a7386b149fd6eae1f3b4e221281620'
MODEL = {'model': 'gpt-6-luna', 'reasoning': 'none', 'max_output_tokens': 2048,
         'generation': {'temperature': 0}, 'format_repair': {'temperature': 0.7, 'top_p': 0.95},
         'store': False, 'concurrency': 1, 'tpm': 200000, 'retries': 2}


def read(path: Path) -> Any:
    return json.loads(path.read_text())


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def reference(path: Path) -> dict[str, str]:
    return {'path': str(path.resolve(strict=True)), 'sha256': digest(path)}


def write_new(path: Path, value: Any) -> None:
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def verify_files(files: dict[str, str]) -> dict[str, str]:
    if not files:
        raise ValueError('Nonempty evidence file map required')
    verified = {}
    for name, expected in files.items():
        path = Path(name)
        if not path.is_absolute() or digest(path) != expected:
            raise ValueError('Evidence path/hash mismatch: ' + name)
        verified[str(path.resolve(strict=True))] = expected
    return verified


def decision_evidence(decision: dict[str, Any], runtime: dict[str, Any],
                      method_commit: str = METHOD_COMMIT) -> dict[str, str]:
    from dataclasses import asdict
    if (decision.get('method_locked') is not True or decision.get('heldout_completed') != 60
            or decision.get('heldout_expected') != 60 or not decision.get('rationale')
            or decision.get('original_method_commit') != method_commit
            or decision.get('runtime_commit') != runtime['commit']):
        raise ValueError('Method decision incomplete or runtime/method mismatch')
    files = verify_files(decision['evidence_files'])
    for key in ('heldout_expected_path', 'heldout_completion_path', 'heldout_gate_path', 'heldout_analysis_path'):
        if str(Path(decision[key]).resolve()) not in files:
            raise ValueError('Decision lacks hash-linked ' + key)
    configs = read(Path(decision['heldout_expected_path']))['runs']
    ids = {stable_hash(asdict(RunConfig(**c)))[:24] for c in configs}
    completion = read(Path(decision['heldout_completion_path']))
    if (len(configs) != 60 or len(ids) != 60 or not isinstance(completion, list)
            or len(completion) != 60 or {r['task_id'] for r in completion} != ids
            or any(r['status'] != 'completed' for r in completion)):
        raise ValueError('Heldout must contain exactly all 60 completed original IDs')
    # Bind actual validation observations to the chosen method, not merely a
    # root-supplied method name beside an unrelated completion list.
    for key in ('original_method_provenance_path', 'validation_design_path'):
        if str(Path(decision[key]).resolve()) not in files:
            raise ValueError('Decision lacks hash-linked ' + key)
    method = read(Path(decision['original_method_provenance_path']))
    method = method.get('runtime', method)
    if (method.get('commit') != method_commit or method.get('dirty') is not False
            or not method.get('source_files')):
        raise ValueError('Original method provenance must identify clean chosen source')
    design = read(Path(decision['validation_design_path']))
    design_configs = [asdict(RunConfig(**c)) for c in design['runs']]
    normalized = [asdict(RunConfig(**c)) for c in configs]
    if design_configs != normalized or design.get('candidate_runtime') != method_commit:
        raise ValueError('Validation matrix differs from hash-linked prospective design')
    result_root = Path(decision['heldout_results_root'])
    if not result_root.is_absolute():
        raise ValueError('Validation results root must be absolute')
    for config in normalized:
        rid = stable_hash(config)[:24]
        result_path = result_root / rid / 'result.json'
        if str(result_path.resolve()) not in files:
            raise ValueError('Decision lacks hash-linked validation result: ' + rid)
        result = read(result_path)
        if (result.get('run_id') != rid or result.get('config') != config
                or result.get('fingerprints', {}).get('config') != stable_hash(config)
                or result.get('fingerprints', {}).get('generator') != method):
            raise ValueError('Validation result configuration/generator mismatch: ' + rid)
    analysis_path = Path(decision['heldout_analysis_path'])
    analysis = read(analysis_path)
    analysis_ids = [rid for row in analysis.get('module_repeat_descriptives', [])
                    for rid in row['run_ids']]
    gate = read(Path(decision['heldout_gate_path']))
    gate_ids = [row['run_id'] for row in gate.get('runs', [])]
    if (len(analysis_ids) != 60 or set(analysis_ids) != ids
            or len(gate_ids) != 60 or set(gate_ids) != ids
            or analysis.get('partial') is not False
            or analysis.get('expected_runs') != 60 or analysis.get('observed_results') != 60
            or analysis.get('protocol_sha256') != digest(Path(decision['heldout_expected_path']))
            or Path(analysis.get('generation_results', '')).resolve() != result_root.resolve()):
        raise ValueError('Validation analysis/gate does not describe the exact completed matrix')
    gate_files = verify_files({str(Path(p).resolve()): h for p, h in gate['provenance'].items()})
    required = [Path(decision['heldout_expected_path']), analysis_path,
                *[result_root / rid / 'result.json' for rid in ids]]
    if any(str(p.resolve()) not in gate_files for p in required):
        raise ValueError('Gate lacks exact protocol/analysis/result provenance')
    files.update(gate_files)
    # No outcome threshold is inspected. This records a root decision, not an
    # automatic favorable-result selector.
    equivalence = decision['method_equivalence']
    if (equivalence.get('attested') is not True or not equivalence.get('rationale')
            or equivalence.get('original_method_commit') != method_commit
            or equivalence.get('runtime_commit') != runtime['commit']):
        raise ValueError('Explicit method equivalence attestation required')
    files.update(verify_files(equivalence['evidence_files']))
    return files


def seal(candidate_path: Path, preflight_path: Path, runtime_receipt_path: Path,
         campaign: Path, decision_path: Path, protocol_files: list[Path],
         analysis_files: list[Path], output: Path, *,
         method_commit: str = METHOD_COMMIT) -> dict[str, Any]:
    """Publish launch.json only after frozen runtime validation; preserve failures."""
    output = output.resolve()
    if output.exists():
        raise FileExistsError('Choose a new sealing directory; previous attempts are immutable')
    candidate = read(candidate_path)
    import adaptive_testgen.generation.engine as engine
    runtime_root = Path(engine.__file__).resolve().parents[3]
    roots = [Path(r['config']['project_root']).resolve() for r in candidate['runs']]
    if output.is_relative_to(runtime_root) or any(output.is_relative_to(root) for root in roots):
        raise ValueError('Seal output must be outside frozen runtime and all SUT projects')
    output.mkdir(parents=True, exist_ok=False)
    try:
        if len(method_commit) != 40 or any(c not in '0123456789abcdef' for c in method_commit):
            raise ValueError('Method commit must be an explicit full lowercase Git SHA')
        write_new(output / 'attempt.json', {'status': 'validating_not_launchable', 'api_calls': 0,
                                          'candidate': reference(candidate_path), 'decision': reference(decision_path)})
        runtime = code_provenance()
        recorded = read(runtime_receipt_path)
        recorded = recorded.get('runtime', recorded)
        if runtime.get('dirty') is not False or runtime != recorded:
            raise ValueError('Loaded runtime must exactly match clean frozen receipt')
        if not protocol_files or not analysis_files:
            raise ValueError('Protocol and analysis files must be explicitly frozen')
        evidence = {str(p.resolve()): digest(p) for p in [candidate_path, preflight_path, runtime_receipt_path,
                    campaign, decision_path, Path(__file__), *protocol_files, *analysis_files]}
        evidence.update(decision_evidence(read(decision_path), runtime, method_commit))
        for path, expected in candidate.get('provenance', {}).items():
            if digest(Path(path)) != expected:
                raise ValueError('Candidate provenance changed: ' + path)
            evidence[str(Path(path).resolve())] = expected
        preflight = read(preflight_path)
        rows = candidate['runs']
        ids = {r['run_id'] for r in rows}
        if len(rows) != 480 or len(ids) != 480 or candidate.get('expected_run_count') != 480:
            raise ValueError('Expected exactly 480 unique candidate cells')
        if (preflight.get('passed') is not True or preflight.get('identities_unchanged') is not True
                or preflight['manifest_sha256'] != digest(candidate_path)
                or preflight['runtime'] != runtime or set(preflight['preflights']) != ids):
            raise ValueError('Preflight does not prove this complete frozen matrix/runtime')
        if not preflight['rows'] or any(r.get('passed') is not True for r in preflight['rows']):
            raise ValueError('Preflight contains unsuccessful evidence')
        for r in preflight['rows']:
            evidence.update(verify_files({r['path']: r['sha256']}))
        for ref in preflight['preflights'].values():
            evidence.update(verify_files({ref['path']: ref['sha256']}))
            evidence.update(verify_files(read(Path(ref['path']))['evidence_files']))
        if not campaign.is_absolute() or campaign.resolve() != Path(candidate['campaign']).resolve():
            raise ValueError('Canonical campaign differs from candidate')
        campaign_config = read(campaign)
        ledger_path = (campaign.parent / campaign_config['ledger']).resolve(strict=True)
        ledger_bytes = ledger_path.read_bytes()
        ledger = json.loads(ledger_bytes)
        ledger_snapshot = output / 'ledger-snapshot.json'
        with ledger_snapshot.open('xb') as stream:
            stream.write(ledger_bytes)
        native = [r for r in rows if r['runner_kind'] == 'native_coverup']
        engines = [r for r in rows if r['runner_kind'] == 'engine']
        core = [r for r in engines if r['treatment'] in {'core-full', 'core-adaptive', 'core-cfg', 'core-legacy_backward'}]
        if (len(native), len(engines), len(core)) != (24, 456, 288):
            raise ValueError('Candidate native/engine/core counts differ from protocol')
        native_receipts = {digest(Path(r['config']['source_receipt'])) for r in native}
        if len(native_receipts) != 1:
            raise ValueError('Native source receipts differ')
        freeze = {'schema_version': 1, 'campaign_sha256': digest(campaign), 'ledger_path': str(ledger_path),
                  'ledger_limits': ledger['limits'], 'prices': ledger['prices'], 'runtime': runtime,
                  'model': MODEL, 'matrix_sha256': stable_hash(rows), 'projects': preflight['projects'],
                  'environments': preflight['environments'], 'preflights': preflight['preflights'],
                  'native_receipt_sha256': next(iter(native_receipts)), 'evidence_files': evidence,
                  'decision': reference(decision_path), 'original_method_commit': method_commit,
                  'ledger_snapshot_at_seal': reference(ledger_snapshot)}
        freeze_path = output / 'freeze-receipt.json'
        write_new(freeze_path, freeze)
        launch = copy.deepcopy(candidate)
        launch.update(dry_run_only=False, method_lock_required=False, protocol_finalization_required=False,
                      status='sealed_validation_passed', freeze_receipt=reference(freeze_path))
        validation = validate(launch, campaign)
        if code_provenance() != runtime or verify_files(evidence) != evidence:
            raise ValueError('Frozen runtime or sealing inputs changed during validation')
        write_new(output / 'validation.json', validation)
        for name, subset in [('engine', engines), ('native', native), ('core', core)]:
            write_new(output / (name + '.json'), {'dry_run_only': True, 'scope': 'analysis/reference only; execution via launch.json',
                                                  'runs': [r['config'] for r in subset],
                                                  'expected_run_ids': [r['run_id'] for r in subset],
                                                  'launch_matrix_sha256': stable_hash(rows)})
        # Publication is last. Failure paths never expose a launchable master.
        write_new(output / 'launch.json', launch)
        return launch
    except Exception as error:
        write_new(output / 'failure.json', {'status': 'failed_not_launchable',
                                          'error_type': type(error).__name__, 'error': str(error)})
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('candidate', 'preflight', 'runtime-receipt', 'campaign', 'decision', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--method-commit', default=METHOD_COMMIT,
                        help='Full frozen method SHA; defaults to historical V5 for compatibility')
    parser.add_argument('--protocol-file', type=Path, action='append', required=True)
    parser.add_argument('--analysis-file', type=Path, action='append', required=True)
    args = parser.parse_args()
    launch = seal(args.candidate, args.preflight, args.runtime_receipt, args.campaign,
                  args.decision, args.protocol_file, args.analysis_file, args.output,
                  method_commit=args.method_commit)
    print(json.dumps({'sealed': True, 'expected_run_count': launch['expected_run_count'], 'api_calls': 0}))


if __name__ == '__main__':
    main()
