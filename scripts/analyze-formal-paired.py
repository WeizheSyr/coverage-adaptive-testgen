#!/usr/bin/env python3
"""Offline staged formal analysis; preparation is never an analysis attestation."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any


def helper(name: str) -> Any:
    spec = importlib.util.spec_from_file_location('formal_pipeline_'+name.replace('-', '_'),
                                                Path(__file__).with_name(name+'.py'))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


primary = helper('analyze-formal-paired-coverage')
legacy = primary.legacy
require, reference, read, sha = legacy.require, legacy.reference, legacy.read, legacy.file_hash


def ref(path: Path) -> dict[str, str]:
    return {'path': str(path.resolve()), 'sha256': sha(path)}


def write(path: Path, value: Any) -> None:
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def validate_terminal(expected: dict[str, Any], status: list[dict[str, Any]], completion: dict[str, Any]) -> None:
    planned = [('native' if r['runner_kind'] == 'native_coverup' else 'adaptive', r['run_id']) for r in expected['runs']]
    require(len(planned) == len(set(planned)) == 648 and len(status) == 648 and
            [(r['arm'], r['run_id']) for r in status] == planned, 'Terminal population/order differs from formal648')
    require(all(r['status'] in {'completed', 'failed', 'cancelled'} for r in status), 'Formal tasks still nonterminal')
    require(type(completion['exit_code']) is int, 'Missing actual wrapper terminal exit')


def stage_commands(plan: dict[str, Any], output: Path) -> list[dict[str, Any]]:
    scripts = Path(plan['runtime_path'])/'scripts'
    def command(name: str, args: list[Any]) -> list[str]:
        return [sys.executable, str(scripts/name), *map(str, args)]
    return [
        {'name': 'normalize_engine', 'output': str(output/'normalized-engine.json'), 'command': command(
            'normalize-formal-engine-results.py', ['--manifest', output/'normalization-manifest.json',
            '--audit-dir', plan['audit_dir'], '--output', output/'normalized-engine.json'])},
        {'name': 'secondary_controls', 'output': str(output/'secondary-controls.json'), 'command': command(
            'formal-control-statistics.py', ['--expected', plan['expected']['path'], '--rows', output/'normalized-rows.json',
            '--output', output/'secondary-controls.json'])},
        {'name': 'core_sent_audit', 'output': str(output/'sent-contexts/audit.json'), 'command': command(
            'audit-sent-contexts.py', ['--runs', output/'core-input-index', '--ledger', output/'ledger-snapshot.json',
            '--audit-dir', plan['audit_dir'], '--output', output/'sent-contexts'])},
        {'name': 'core_decomposition', 'output': str(output/'branch-actual/decomposition.json'), 'command': command(
            'decompose-elimination-tokens.py', ['--audit', output/'sent-contexts/audit.json', '--mode', 'actual',
            '--expected-commit', plan['runtime']['commit'], '--output', output/'branch-actual'])},
        {'name': 'core_branch_gate', 'output': str(output/'branch-gate.json'), 'command': command(
            'evaluate-adaptive-branch-gates.py', ['--design', plan['core_branch_design']['path'],
            '--protocol', plan['core_branch_protocol']['path'], '--decomposition', output/'branch-actual/decomposition.json',
            '--results', plan['engine_results_root'], '--ledger', output/'ledger-snapshot.json',
            '--audit-dir', plan['audit_dir'], '--output', output/'branch-gate.json'])},
        {'name': 'primary_coverage', 'output': str(output/'primary/primary-coverage.json'), 'command': command(
            'analyze-formal-paired-coverage.py', ['--manifest', output/'primary-manifest.json',
            '--audit-dir', plan['audit_dir'], '--output', output/'primary'])},
        {'name': 'all_engine_sent_audit', 'output': str(output/'all-sent-contexts/audit.json'), 'command': command(
            'audit-sent-contexts.py', ['--runs', plan['engine_results_root'], '--ledger', output/'ledger-snapshot.json',
            '--audit-dir', plan['audit_dir'], '--output', output/'all-sent-contexts'])},
    ]


def index_core(expected: dict[str, Any], root: Path, destination: Path) -> dict[str, Any]:
    core = [r for r in expected['runs'] if r['treatment'] == 'core-adaptive']
    require(len(core) == 72 and len({r['run_id'] for r in core}) == 72, 'Expected core Adaptive72 only')
    destination.mkdir(exist_ok=False)
    inventory = {}
    for row in core:
        rid = row['run_id']
        original = (root/rid).resolve(strict=True)
        require(original.parent == root.resolve(), 'Core result path escapes actual launch output')
        inventory[rid] = {name: ref(original/name) for name in ('result.json', 'checkpoint.json')}
        (destination/rid).symlink_to(original, target_is_directory=True)
    write(destination/'index-provenance.json', {'scope': 'read-only original run symlinks, no generated or copied endpoints',
                                               'runs': inventory})
    return inventory


def replay_native(row: dict[str, Any], target: dict[str, Any], plan: dict[str, Any], output: Path) -> tuple[str, dict[str, Any]]:
    rid = row['run_id']
    artifact = Path(plan['native_results_root'])/rid/'adaptation-result.json'
    log = output/'replay-logs'/(rid+'.log')
    result = output/'canonical-native'/rid/'result.json'
    payload = {'artifact': str(artifact), 'output': str(output/'canonical-native'),
               'python': target['python'], 'environment': plan['preflight_data']['environments'][target['python']],
               'runtime': plan['runtime']}
    code = """import json,sys
from pathlib import Path
from adaptive_testgen.evaluation.coverup_replay import replay_coverup
x=json.loads(sys.argv[1])
replay_coverup(Path(x['artifact']),Path(x['output']),python=x['python'],expected_environment=x['environment'],timeout=30,stability_repeats=2,expected_evaluation_provenance=x['runtime'])
"""
    command = [sys.executable, '-c', code, json.dumps(payload)]
    failure = None
    if not artifact.exists():
        failure = 'Missing terminal native adaptation artifact'
    else:
        with log.open('xb') as stream:
            try:
                process = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True,
                    env=dict(os.environ, PYTHONPATH=str(Path(plan['runtime_path'])/'src')))
                try:
                    if process.wait(timeout=240):
                        failure = 'Canonical replay subprocess failed'
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                    failure = 'Canonical replay process group killed and drained after 240 seconds'
            except OSError as error:
                failure = 'Canonical replay infrastructure error: '+type(error).__name__
        if failure is None and not result.exists():
            failure = 'Canonical replay returned without result'
    if failure:
        path = log.with_name(rid+'-unavailable.json')
        write(path, {'run_id': rid, 'status': 'unavailable', 'reason': failure, 'api_calls': 0,
                     'artifact': ref(artifact) if artifact.exists() else None, 'command': command,
                     'log': ref(log) if log.exists() else None})
        return rid, {'status': 'unavailable', 'reason': failure, 'evidence': ref(path)}
    value = read(result)
    require(value['run_id'] == rid and value['evaluation_provenance']['generator'] == plan['runtime'],
            'Canonical replay identity/runtime differs')
    return rid, ref(result)


def auxiliary_exposure(expected: dict[str, Any], audit: dict[str, Any]) -> dict[str, Any]:
    """Treatment-labelled actual views; unmapped compression stays conservative/NA."""
    from adaptive_testgen.schema import ContextView
    exposure = helper('analyze-prompt-only-ablation')
    decomposition = helper('decompose-elimination-tokens')
    planned = {r['run_id']: r for r in expected['runs'] if r['runner_kind'] == 'engine'}
    audited = {r['run_id']: r for r in audit['runs']}
    require(len(audit['runs']) == len(audited) == len(planned) == 576 and set(audited) == set(planned),
            'Auxiliary sent audit must contain exact engine576')
    states, hashes = {}, {}
    for rid, record in audited.items():
        path = Path(record['checkpoint'])
        state = reference({'path': str(path), 'sha256': record['checkpoint_sha256']})['state']
        require(state['run_id'] == rid and state['config'] == planned[rid]['config'], 'Auxiliary checkpoint identity differs')
        states[rid] = state
        hashes[str(path.resolve())] = record['checkpoint_sha256']
    rows, excluded = [], []
    for item in audit['contexts']:
        rid, index = item['run_id'], item['context_index']
        require(rid in states, 'Unexpected auxiliary context run')
        if item['status'] != 'sent_exact':
            excluded.append(dict(item, treatment=planned[rid]['treatment']))
            continue
        state = states[rid]
        source_path = Path(state['config']['project_root'])/state['config']['target_file']
        source = source_path.read_text()
        saved = state['contexts'][index]
        view = ContextView(**saved['view'])
        require(decomposition.digest(source) == view.source_hash, 'Auxiliary original source changed')
        hashes[str(source_path.resolve())] = sha(source_path)
        row = exposure.source_metrics(source, state, index)
        row['dependency_scope_note'] = 'Dependencies and history are excluded from this source/anchor/support union. Their content and exposure may differ across treatments; no shared-content or complete-payload exposure claim is made.'
        focus = row['active_qualname']
        # Prompt-only E is an entire module: never compare it to callable R/F.
        scope = None if row['source_presentation'] == 'prompt_only' else focus
        row['decomposition'] = decomposition.decompose(source, scope, view, saved.get('target_anchors'))
        if not row['decomposition']['source_tokens']['decomposition_supported']:
            row['decomposition']['source_rendering']['applied_pruning_guard_rewrite_F_minus_G'] = None
            row['decomposition']['source_rendering']['applied_annotation_G_minus_E'] = None
            for key in ('retained_original_statement_heads', 'deleted_original_statement_heads',
                        'source_plus_anchors_retained_heads', 'source_plus_anchors_deleted_heads'):
                row['decomposition'][key] = None
        row.update(run_id=rid, context_index=index, treatment=planned[rid]['treatment'],
                   target_id=planned[rid]['target_id'], repeat=planned[rid]['repeat'],
                   strategy=state['config']['strategy'],
                   phase=saved.get('reason', 'initial' if index == 0 else 'coverage_gain'),
                   **decomposition.request_weights(audit['requests'], rid, index))
        rows.append(row)
    return {'schema_version': 1, 'scope': 'all576_actual_treatment_labelled_contexts', 'engine_count': 576,
            'contexts': rows, 'excluded_contexts': excluded,
            'unattributed_requests': [r for r in audit['requests'] if r['match_status'] != 'exact_unique'],
            'structural_decomposition_unsupported': [
                {'run_id': r['run_id'], 'context_index': r['context_index'], 'treatment': r['treatment']}
                for r in rows if not r['decomposition']['source_tokens']['decomposition_supported']],
            'aggregation_note': 'Per-context rows retain request/history weights; treatment identities never merged by strategy. Non-AST structural savings are null, not zero. Dependencies excluded from exposure union.',
            'provenance': hashes}


def normalization_manifest(plan: dict[str, Any], snapshot: Path) -> dict[str, Any]:
    base = {k: plan[k] for k in ('expected', 'launch_receipt', 'seal', 'analysis_freeze',
                                'runtime', 'original_auxiliary_selection')}
    return dict(base, ledger_snapshot=ref(snapshot))


def execute(plan: dict[str, Any], output: Path) -> None:
    required = ('expected', 'launch_receipt', 'seal', 'analysis_freeze', 'completion_receipt',
                'comparison_policy', 'original_auxiliary_selection', 'core_branch_protocol', 'core_branch_design', 'batch_status')
    loaded = {k: reference(plan[k]) for k in required if k != 'comparison_policy'}
    require(sha(Path(plan['comparison_policy']['path'])) == plan['comparison_policy']['sha256'], 'Comparison policy changed')
    expected, launch, seal, freeze = (loaded[k] for k in ('expected', 'launch_receipt', 'seal', 'analysis_freeze'))
    legacy.verify_hashes(freeze['files'])
    legacy.verify_hashes(seal['files'])
    primary.verify_analysis_implementation(plan['runtime'], freeze)
    scripts = Path(plan['runtime_path'])/'scripts'
    for name in ('analyze-formal-paired.py', 'normalize-formal-engine-results.py', 'formal-control-statistics.py',
                 'audit-sent-contexts.py', 'decompose-elimination-tokens.py', 'analyze-prompt-only-ablation.py'):
        require(freeze['files'].get(str((scripts/name).resolve())) == sha(scripts/name), 'Unfrozen stage implementation')
    require(Path(__file__).resolve() == (scripts/'analyze-formal-paired.py').resolve(), 'Wrong orchestrator runtime path')
    require(launch['seal'] == plan['seal'] and launch['expected'] == plan['expected'] and
            launch['runtime'] == seal['runtime'] == plan['runtime'], 'Formal receipt/seal differs')
    actual_manifest = reference(launch['manifest'])
    require(launch['manifest'] == seal['manifest'] and actual_manifest['adaptive_output_root'] == plan['engine_results_root'] and
            actual_manifest['native_output_root'] == plan['native_results_root'] and
            launch['ledger'] == plan['canonical_ledger'], 'Analysis points at different launch outputs/ledger')
    completion = loaded['completion_receipt']
    require(completion['launch_receipt'] == plan['launch_receipt'] and completion['seal'] == plan['seal'],
            'Wrapper completion does not bind actual launch/seal')
    status = loaded['batch_status']
    validate_terminal(expected, status, completion)
    if completion['exit_code'] != 0 or any(r['status'] != 'completed' for r in status):
        write(output/'analysis-incomplete.json', {'reason': 'Terminal formal batch has failed/cancelled tasks',
              'batch_status': plan['batch_status'], 'completion': plan['completion_receipt'], 'api_calls': 0})
        return
    proof = reference(launch['preflight'])
    primary.validate_preflight(proof, plan['expected'], plan['runtime'])
    primary_design, _ = primary.primary_design(expected, proof)
    protocol = loaded['core_branch_protocol']
    require(protocol['design'] == plan['core_branch_design'] and loaded['core_branch_design'] == primary_design,
            'Mechanism design differs from formal primary fixed population')
    from adaptive_testgen.generation.engine import RunConfig, config_dict
    plans = {primary.digest(config_dict(RunConfig(**c)))[:24]: config_dict(RunConfig(**c)) for c in protocol['runs']}
    require(plans == {r['run_id']: r['config'] for r in expected['runs'] if r['treatment'] == 'core-adaptive'},
            'Mechanism protocol includes non-core or changed configurations')
    snapshot = output/'ledger-snapshot.json'
    snapshot.write_bytes(Path(plan['canonical_ledger']).read_bytes())
    base = normalization_manifest(plan, snapshot)
    write(output/'normalization-manifest.json', base)
    index = index_core(expected, Path(plan['engine_results_root']), output/'core-input-index')
    write(output/'core-input-provenance.json', index)
    commands = stage_commands(plan, output)
    write(output/'stage-plan.json', {'status': 'planned_not_executed', 'stages': commands, 'native_replays': 72})
    completed = []
    def stage(item: dict[str, Any]) -> None:
        started = time.time()
        with (output/'logs'/(item['name']+'.log')).open('xb') as stream:
            process = subprocess.run(item['command'], stdout=stream, stderr=subprocess.STDOUT,
                                     env=dict(os.environ, PYTHONPATH=str(Path(plan['runtime_path'])/'src')), check=False)
        record = dict(item, exit_code=process.returncode, started_at=started, finished_at=time.time())
        if process.returncode == 0:
            require(Path(item['output']).is_file(), 'Stage did not produce declared artifact')
            record['artifact'] = ref(Path(item['output']))
        write(output/'logs'/(item['name']+'-receipt.json'), record)
        require(process.returncode == 0, 'Offline stage failed: '+item['name'])
        completed.append(record)
    stage(commands[0])
    normalized = read(output/'normalized-engine.json')
    require(normalized['expected'] == plan['expected'] and normalized['runtime'] == plan['runtime'] and
            len(normalized['rows']) == 576, 'Normalizer returned wrong population/runtime')
    legacy.verify_hashes(normalized['provenance'])
    write(output/'normalized-rows.json', normalized['rows'])
    write(output/'normalized-rows-provenance.json', {'source_bundle': ref(output/'normalized-engine.json'),
                                                   'rows': ref(output/'normalized-rows.json')})
    for command in commands[1:5]:
        stage(command)
    all_audit = commands[6]
    stage(all_audit)
    exposure = auxiliary_exposure(expected, read(Path(all_audit['output'])))
    write(output/'auxiliary-source-exposure.json', exposure)
    completed.append({'name': 'all_engine_source_exposure', 'exit_code': 0,
                      'implementation': ref(Path(__file__)), 'audit': ref(Path(all_audit['output'])),
                      'artifact': ref(output/'auxiliary-source-exposure.json')})
    (output/'canonical-native').mkdir()
    (output/'replay-logs').mkdir()
    native_rows = [r for r in expected['runs'] if r['runner_kind'] == 'native_coverup']
    require(len(native_rows) == 72, 'Native population differs')
    replay = {'runtime': plan['runtime'], 'timeout': 30, 'stability_repeats': 2, 'results': {},
              'api_calls': 0, 'ledger_writes': 0, 'launch_receipt': plan['launch_receipt'], 'batch_status': plan['batch_status']}
    replay_plan = dict(plan, preflight_data=proof)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for rid, value in pool.map(lambda row: replay_native(row, expected['target_metadata'][row['target_id']], replay_plan, output), native_rows):
            replay['results'][rid] = value
            print(json.dumps({'native_replay_finished': rid, 'status': value.get('status', 'measured')}), flush=True)
    write(output/'canonical-replay-receipt.json', replay)
    unavailable = [rid for rid, value in replay['results'].items() if value.get('status') == 'unavailable']
    if unavailable:
        write(output/'analysis-incomplete.json', {'reason': 'Native canonical evidence unavailable', 'native_ids': unavailable,
              'replay_receipt': ref(output/'canonical-replay-receipt.json'), 'completed_stages': completed, 'api_calls': 0})
        return
    cells = []
    for pair in expected['native_pairs']:
        target = expected['target_metadata'][pair['target_id']]
        cells.append({'module_id': target['project_root']+'::'+target['target_file'], 'repeat': pair['repeat'],
            'adaptive_run_id': pair['adaptive_run_id'], 'native_run_id': pair['native_run_id'],
            'adaptive_result': ref(Path(plan['engine_results_root'])/pair['adaptive_run_id']/'result.json'),
            'native_artifact': str(Path(plan['native_results_root'])/pair['native_run_id']/'adaptation-result.json'),
            'native_replay_result': str(output/'canonical-native'/pair['native_run_id']/'result.json'),
            'project_root': target['project_root'], 'target_file': target['target_file'],
            'canonical_environment_fingerprint': proof['environments'][target['python']], 'source_sha256': target['source_sha256']})
    primary_manifest = dict(base, cells=cells, canonical_replay_receipt=ref(output/'canonical-replay-receipt.json'),
        comparison_policy=plan['comparison_policy'], original_auxiliary_selection=plan['original_auxiliary_selection'],
        adaptive_branch_gate=ref(output/'branch-gate.json'), branch_inputs={
            'design': plan['core_branch_design'], 'protocol': plan['core_branch_protocol'],
            'decomposition': ref(output/'branch-actual/decomposition.json'), 'results_root': plan['engine_results_root']})
    write(output/'primary-manifest.json', primary_manifest)
    stage(commands[5])
    legacy.verify_hashes(freeze['files'])
    legacy.verify_hashes(seal['files'])
    for record in completed:
        require(reference(record['artifact']) is not None, 'Completed stage artifact unavailable')
    write(output/'analysis-completed.json', {'status': 'completed_declared_stages_not_scientific_pass',
          'expected': plan['expected'], 'runtime': plan['runtime'], 'engine_count': 576, 'native_count': 72,
          'stages': completed, 'replay_receipt': ref(output/'canonical-replay-receipt.json'),
          'primary_manifest': ref(output/'primary-manifest.json'), 'ledger_snapshot': ref(snapshot),
          'api_calls': 0, 'ledger_writes': 0})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    require(not args.output.exists(), 'Refuse analysis output overwrite')
    plan = read(args.plan)
    require(plan['schema_version'] == 1 and plan['scope'] == 'formal648_offline', 'Wrong analysis plan scope')
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output/'logs').mkdir()
    write(args.output/'input-plan.json', {'plan': ref(args.plan), 'prepare_only': args.prepare_only})
    if args.prepare_only:
        write(args.output/'prepared-stages.json', {'status': 'prepared_only_not_validated_or_executed',
              'stages': stage_commands(plan, args.output), 'native_replays_planned': 72, 'internal_stages': ['all_engine_source_exposure'], 'api_calls': 0,
              'cannot_substitute_for_analysis_bundle_verification': True})
        return
    try:
        execute(plan, args.output)
    except Exception as error:
        write(args.output/'analysis-failed.json', {'status': 'failed_no_complete_claim',
              'error_type': type(error).__name__, 'error': str(error), 'api_calls': 0, 'ledger_writes': 0})
        raise


if __name__ == '__main__':
    main()
