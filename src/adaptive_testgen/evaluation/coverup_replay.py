"""Offline native CoverUp suite replay, with no generation or ledger mutation."""
from __future__ import annotations

import json
import time
from hashlib import sha256
from pathlib import Path
from typing import Any

from adaptive_testgen.evaluation.finalize import _reference, environment_fingerprint
from adaptive_testgen.execution import Runner
from adaptive_testgen.generation.engine import code_provenance, project_hashes
from adaptive_testgen.runtime.storage import atomic_json
from adaptive_testgen.schema import SCHEMA_VERSION, Coverage, ExecutionResult, stable_hash

MEASUREMENT_SCHEMA = 'canonical-source-v2'
TRACK = 'upstream_coverup_transport_sandbox_adaptation'


def _inventory(root: Path) -> dict[str, dict[str, Any]]:
    if any(p.is_symlink() for p in root.rglob('*')):
        raise ValueError('Symlinks are not supported in immutable replay inputs')
    return {str(p.relative_to(root)): _reference(p) for p in sorted(root.rglob('*')) if p.is_file()}


def inspect_native(artifact: Path) -> dict[str, Any]:
    """Validate available native evidence without executing generated code."""
    artifact = artifact.resolve()
    native = json.loads(artifact.read_text())
    if native.get('track') != TRACK:
        raise ValueError('Unsupported native artifact track')
    config = native['config']
    root = Path(config['project_root']).resolve()
    source = {name: entry['sha256'] for name, entry in _inventory(root).items()}
    if source != native['source_hashes']:
        raise ValueError('Original project source changed')
    expected = 'coverup-' + stable_hash({'config': config, 'source': source,
                                        'upstream': native['upstream_commit']})[:24]
    if native['run_id'] != expected:
        raise ValueError('Native run identity mismatch')
    receipt_path = Path(config['source_receipt']) if config.get('source_receipt') else (
        Path(__file__).resolve().parents[3] / 'artifacts/baselines/coverup-historical/source-receipt.json')
    receipt = json.loads(receipt_path.read_text())
    if (_reference(receipt_path)['sha256'] != native['upstream_receipt_sha256']
            or receipt['commit'] != native['upstream_commit']):
        raise ValueError('Native upstream receipt mismatch')
    targets = config['module_files']
    if len(targets) != 1:
        raise ValueError('Report bridge currently requires exactly one native module')
    target = targets[0]
    if Path(target).is_absolute() or '..' in Path(target).parts or target not in source:
        raise ValueError('Native target is outside recorded project')
    artifacts = _inventory(artifact.parent)
    names = native['generated_tests']
    if len(set(names)) != len(names):
        raise ValueError('Duplicate native test files')
    suite = {}
    for name in names:
        relative = Path(name)
        if (relative.is_absolute() or '..' in relative.parts or len(relative.parts) != 2
                or relative.parts[0] != 'tests' or relative.suffix != '.py' or name not in artifacts):
            raise ValueError('Unsafe or missing native test path')
        suite[relative.name] = (artifact.parent / name).read_text()
    actual = {str(p.relative_to(artifact.parent)) for p in (artifact.parent / 'tests').rglob('*.py')}
    if actual != set(names):
        raise ValueError('Native test inventory differs from recorded suite')
    return {'native': native, 'suite': suite, 'artifacts': artifacts,
            'receipt': _reference(receipt_path), 'target': target}


def replay_coverup(artifact: Path, output_root: Path, *, python: str,
                   expected_environment: str, timeout: float = 60, stability_repeats: int = 2,
                   prefix_manifest: Path | None = None,
                   expected_evaluation_provenance: dict[str, Any] | None = None) -> dict[str, Any]:
    """Remeasure a stopped native run in the declared common SUT environment.

    Historical package metadata describes the generation environment; it is not
    substituted for the independently supplied common evaluator fingerprint.
    Optional prefix order must be explicitly attested by a separate manifest.
    """
    if timeout <= 0 or stability_repeats < 2 or not expected_environment:
        raise ValueError('Require positive timeout, at least two replays, and expected environment')
    started = time.monotonic()
    evaluator = code_provenance()
    if expected_evaluation_provenance is not None and evaluator != expected_evaluation_provenance:
        raise ValueError('Evaluator differs from frozen provenance')
    artifact, output_root = artifact.resolve(), output_root.resolve()
    inspected = inspect_native(artifact)
    native, suite = inspected['native'], inspected['suite']
    root = Path(native['config']['project_root']).resolve()
    if output_root.is_relative_to(artifact.parent) or output_root.is_relative_to(root):
        raise ValueError('Derived output must be outside original artifacts and project')
    output = output_root / native['run_id']
    if output.exists():
        raise FileExistsError(f'Derived run exists: {output}')
    environment = environment_fingerprint(python)
    if environment != expected_environment:
        raise ValueError('Common evaluator environment mismatch')
    order: list[str] = []
    prefix_reference = None
    if prefix_manifest is not None:
        prefix_reference = _reference(prefix_manifest)
        manifest = json.loads(prefix_manifest.read_text())
        if (manifest.get('native_artifact_sha256') != _reference(artifact)['sha256']
                or not manifest.get('order_evidence') or manifest.get('kind') != 'attested_native_acceptance_order'):
            raise ValueError('Prefix order requires explicit native acceptance evidence')
        order = manifest['files']
        if len(order) != len(set(order)) or set(order) != set(suite):
            raise ValueError('Prefix order must cover each native accepted file once')
        if manifest.get('test_sha256') != {k: sha256(v.encode()).hexdigest() for k, v in suite.items()}:
            raise ValueError('Prefix suite hashes mismatch')
    runner = Runner(root, python, timeout, backend='bubblewrap')

    def replay(tests: dict[str, str]) -> ExecutionResult:
        result = runner.stable_suite(tests, [inspected['target']], stability_repeats)
        if result.details.get('measurement_schema') != MEASUREMENT_SCHEMA:
            raise ValueError('Runner lacks canonical-source-v2 measurement proof')
        if not result.coverage.universe:
            raise ValueError('Empty canonical target universe')
        return result

    initial_execution = replay({})
    if initial_execution.outcome != 'no_tests' or initial_execution.coverage.covered:
        raise ValueError('Empty initial suite did not yield untouched canonical universe')
    initial = initial_execution.coverage
    trajectory = []
    prefix: dict[str, str] = {}
    for name in order:
        prefix[name] = suite[name]
        execution = replay(prefix)
        if execution.coverage.universe != initial.universe:
            raise ValueError('Prefix denominator drift')
        trajectory.append({'filename': name, 'suite_sha256': stable_hash(prefix),
                           'execution': execution.to_dict(), 'native_admission_revalidated': False})
    final_execution = replay(suite)
    if final_execution.coverage.universe != initial.universe:
        raise ValueError('Final denominator drift')
    valid = final_execution.outcome == ('passed' if suite else 'no_tests')
    final = final_execution.coverage if valid else Coverage(initial.universe)
    # Native config remains intact in native_generation; this projection identifies
    # a distinct algorithm and preserves every native budget in report protocol.
    config = {**native['config'], 'python': python, 'target_file': inspected['target'],
              'qualname': None, 'strategy': 'coverup_native', 'history': 'native',
              'dependencies': 'native', 'compression': None,
              'native_generation_python': native['config']['python'],
              'model_identity': None, 'model_identity_na_reason': 'not recorded in native adaptation result'}
    provenance = {'kind': 'native_coverup_canonical_stable_suite_replay', 'generator': evaluator,
                  'measurement_schema': MEASUREMENT_SCHEMA, 'environment': environment,
                  'backend': 'bubblewrap', 'api_calls': 0, 'ledger_writes': 0,
                  'original_artifacts': inspected['artifacts'], 'upstream_receipt': inspected['receipt'],
                  'prefix_manifest': prefix_reference, 'initial_execution': initial_execution.to_dict(),
                  'elapsed_seconds': time.monotonic() - started,
                  'native_environment_validation': 'recorded package inventory preserved; historical interpreter build unavailable'}
    result = {'schema_version': SCHEMA_VERSION, 'run_id': native['run_id'], 'config': config,
              'fingerprints': {'config': stable_hash(config), 'project': project_hashes(root),
                               'environment': environment,
                               'generator': {'upstream_commit': native['upstream_commit'],
                                             'upstream_receipt_sha256': native['upstream_receipt_sha256'],
                                             'native_environment': native['environment'],
                                             'adapter_code_fingerprint': 'not recorded'}},
              'initial_coverage': initial.to_dict(), 'coverage': final.to_dict(), 'valid': valid,
              'final_execution': final_execution.to_dict() if suite else None,
              'candidates': [], 'accepted_count': None, 'contexts': [],
              'candidate_validity_scope': 'unavailable_native_candidate_observations',
              'native_accepted_test_files': sorted(suite), 'baseline_kind': 'coverup_native',
              'baseline_generation_provenance': {'native_artifact': _reference(artifact),
                                                 'upstream_commit': native['upstream_commit'],
                                                 'upstream_receipt': inspected['receipt']}, 'candidate_trajectory_compatible': False,
              'replayed_native_prefixes': trajectory, 'prefix_scope': 'attested native file order' if order else 'unavailable',
              'measurement_schema': MEASUREMENT_SCHEMA, 'stop_reason': native['stop_reason'],
              'wall_seconds': native['wall_seconds'], 'wall_time_comparable': False,
              'wall_time_source': 'native_adapter_recorded_timer',
              'timing_scope': 'native passes and broker; independent canonical replay excluded',
              'native_generation': native, 'original_native_artifact': _reference(artifact),
              'evaluation_provenance': provenance, 'engine_checkpoint_compatible': False}
    if (inspect_native(artifact) != inspected or environment_fingerprint(python) != environment
            or code_provenance() != evaluator
            or (prefix_manifest is not None and _reference(prefix_manifest) != prefix_reference)):
        raise ValueError('Replay inputs, environment, or evaluator changed')
    output.mkdir(parents=True, exist_ok=False)
    atomic_json(output / 'result.json', result)
    atomic_json(output / 'accepted_suite.json', suite)
    return result
