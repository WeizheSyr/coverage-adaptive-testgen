"""Explicit completed-run migration to canonical-source-v2; no generation or accounting."""
from __future__ import annotations

import ast
import copy
import json
import time
from pathlib import Path
from typing import Any

from adaptive_testgen.analysis.source import select_target
from adaptive_testgen.evaluation.finalize import _reference, environment_fingerprint
from adaptive_testgen.execution import Runner
from adaptive_testgen.generation.engine import RunConfig, code_provenance, project_hashes
from adaptive_testgen.runtime.storage import atomic_json
from adaptive_testgen.schema import SCHEMA_VERSION, Coverage, ExecutionResult, stable_hash

MEASUREMENT_SCHEMA = 'canonical-source-v2'


def remeasure_completed(checkpoint: Path, output_root: Path, *,
                        expected_evaluation_provenance: dict[str, Any] | None = None) -> dict[str, Any]:
    """Replay initial, every accepted prefix, then final suite under canonical coverage.

    This explicitly permits only an expanded original denominator. Historical
    candidates and stop events remain unchanged; the new trajectory is separate.
    """
    started = time.monotonic()
    evaluator = code_provenance()
    if expected_evaluation_provenance is not None and evaluator != expected_evaluation_provenance:
        raise ValueError('Evaluator differs from frozen provenance')
    checkpoint, output_root = checkpoint.resolve(), output_root.resolve()
    original_dir = checkpoint.parent
    if output_root.is_relative_to(original_dir):
        raise ValueError('Derived output must be outside original run')
    files = {str(p.relative_to(original_dir)): _reference(p) for p in original_dir.rglob('*') if p.is_file()}
    envelope = json.loads(checkpoint.read_text())
    state = envelope['state']
    if envelope.get('schema_version') != SCHEMA_VERSION or envelope.get('sha256') != stable_hash(state):
        raise ValueError('Checkpoint checksum/schema mismatch')
    original = state.get('result')
    result_path = original_dir / 'result.json'
    if original is None or not result_path.is_file():
        raise ValueError('Canonical migration requires a completed checkpoint and result')
    if json.loads(result_path.read_text()) != original:
        raise ValueError('Result disagrees with committed checkpoint')
    config_data, fingerprints = state['config'], state['fingerprints']
    if (fingerprints['config'] != stable_hash(config_data)
            or state['run_id'] != stable_hash(config_data)[:24]
            or original['run_id'] != state['run_id'] or original['config'] != config_data
            or original['fingerprints'] != fingerprints):
        raise ValueError('Generation identity mismatch')
    if original['candidates'] != state['candidates'] or original['initial_coverage'] != state['initial_coverage']:
        raise ValueError('Historical trajectory disagrees with checkpoint')
    output = output_root / state['run_id']
    if output.exists():
        raise FileExistsError(f'Derived run exists: {output}')
    config = RunConfig(**config_data)
    config.validate()
    if config.backend != 'bubblewrap':
        raise ValueError('Canonical migration requires Bubblewrap')
    root = Path(config.project_root).resolve()
    if output.is_relative_to(root):
        raise ValueError('Derived output must not modify original project source')
    if project_hashes(root) != fingerprints['project']:
        raise ValueError('Original source changed')
    environment = environment_fingerprint(config.python)
    if environment != fingerprints['environment']:
        raise ValueError('Original environment changed')
    source = (root / config.target_file).read_text()
    node = select_target(ast.parse(source), config.qualname)
    first = min([getattr(node, 'lineno', 1), *[d.lineno for d in getattr(node, 'decorator_list', [])]])
    last = getattr(node, 'end_lineno', len(source.splitlines()))
    runner = Runner(root, config.python, config.timeout, backend='bubblewrap')

    def replay(suite: dict[str, str]) -> ExecutionResult:
        execution = runner.stable_suite(suite, [config.target_file], config.stability_repeats)
        if execution.details.get('measurement_schema') != MEASUREMENT_SCHEMA:
            raise ValueError('Runner lacks canonical-source-v2 measurement proof')
        universe = {t for t in execution.coverage.universe
                    if t.path == config.target_file and first <= t.line <= last}
        execution.coverage = Coverage(universe, execution.coverage.covered & universe)
        if not universe or execution.outcome != ('passed' if suite else 'no_tests'):
            raise ValueError(f'Canonical stable suite replay failed: {execution.outcome}')
        return execution

    initial_suite = dict(config.initial_tests or {})
    initial_execution = replay(initial_suite)
    initial = initial_execution.coverage
    old_initial = Coverage.from_dict(original['initial_coverage'])
    old_final = Coverage.from_dict(original['coverage'])
    if not old_initial.universe <= initial.universe or not old_final.universe <= initial.universe:
        raise ValueError('Canonical migration cannot remove original universe targets')
    if old_initial.covered != initial.covered:
        raise ValueError('Canonical migration changed initial covered targets')
    accepted = [candidate for candidate in state['candidates'] if candidate['accepted']]
    if len(accepted) != original['accepted_count']:
        raise ValueError('Accepted count mismatch')
    suite, previous, trajectory = dict(initial_suite), initial.covered, []
    for candidate in accepted:
        name, code = candidate['filename'], candidate['code']
        if name in suite:
            raise ValueError('Accepted filename overwrites prior suite')
        suite[name] = code
        execution = replay(suite)
        coverage = execution.coverage
        if coverage.universe != initial.universe:
            raise ValueError('Canonical prefix denominator drift')
        gain = coverage.covered - previous
        if not previous <= coverage.covered or not gain:
            raise ValueError(f'Original admission no longer has positive nonregressing gain: round {candidate["round"]}')
        trajectory.append({'original_round': candidate['round'], 'filename': name,
                           'suite_sha256': stable_hash(suite), 'execution': execution.to_dict(),
                           'gain': Coverage(gain, gain).to_dict(), 'admission_verified': True})
        previous = coverage.covered
    if suite != state['suite']:
        raise ValueError('Accepted prefixes do not reconstruct committed final suite')
    final_execution = replay(suite)
    final = final_execution.coverage
    if final.universe != initial.universe or final.covered != previous:
        raise ValueError('Fresh final suite differs from verified accepted prefix')
    if project_hashes(root) != fingerprints['project'] or environment_fingerprint(config.python) != environment:
        raise ValueError('Source/environment changed during replay')
    after = {str(p.relative_to(original_dir)): _reference(p) for p in original_dir.rglob('*') if p.is_file()}
    if files != after or code_provenance() != evaluator:
        raise ValueError('Original artifacts or evaluator changed during replay')
    result = copy.deepcopy(original)
    result.update(valid=True, coverage=final.to_dict(), initial_coverage=initial.to_dict(),
                  final_execution=final_execution.to_dict() if suite else None,
                  measurement_schema=MEASUREMENT_SCHEMA, candidate_trajectory_compatible=False,
                  candidate_validity_scope='historical generation execution outcomes; not canonically remeasured candidates',
                  replayed_accepted_trajectory=trajectory,
                  original_source_checkpoint={**files[checkpoint.name], 'state_sha256': envelope['sha256']},
                  original_source_result=files['result.json'],
                  original_generation_measurement={'initial_coverage': original['initial_coverage'],
                                                   'coverage': original['coverage'], 'valid': original['valid'],
                                                   'final_execution': original.get('final_execution'),
                                                   'measurement_schema': original.get('measurement_schema', 'historical')},
                  evaluation_provenance={
                      'kind': 'explicit_canonical_source_v2_remeasurement', 'generator': evaluator,
                      'measurement_schema': MEASUREMENT_SCHEMA, 'environment': environment,
                      'backend': 'bubblewrap', 'api_calls': 0, 'ledger_writes': 0,
                      'generation_fingerprint_preserved': True, 'original_artifacts': files,
                      'elapsed_seconds': time.monotonic() - started,
                      'initial_execution': initial_execution.to_dict(),
                      'empty_suite_execution': final_execution.to_dict() if not suite else None,
                      'universe_added_since_initial': Coverage(initial.universe - old_initial.universe).to_dict()['universe'],
                      'universe_added_since_final': Coverage(initial.universe - old_final.universe).to_dict()['universe'],
                      'final_covered_added': Coverage(final.covered - old_final.covered).to_dict()['universe'],
                      'final_covered_removed': Coverage(old_final.covered - final.covered).to_dict()['universe'],
                      'scope': 'Post-generation evaluation migration; no generation decisions or stopping events replayed'})
    output.mkdir(parents=True, exist_ok=False)
    atomic_json(output / 'result.json', result)
    atomic_json(output / 'accepted_suite.json', suite)
    return result
