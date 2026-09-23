#!/usr/bin/env python3
"""Materialize a guarded proposal; never execute any experiment or model."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

from adaptive_testgen.baselines.coverup import UPSTREAM_COMMIT, CoverUpConfig
from adaptive_testgen.generation.engine import RunConfig, config_dict
from adaptive_testgen.schema import stable_hash


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('configs/formal-candidate-v6'))
    parser.add_argument('--native-python', default='/root/miniconda3/envs/adaptive-coverup-formal-v5-r2/bin/python')
    parser.add_argument('--thonny-python', default='/root/miniconda3/envs/adaptive-sut-thonny-formal-v5/bin/python')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError(output)
    selection_path = root / 'artifacts/formal-sample-feasibility-v4/selection.json'
    manifest_path = root / 'artifacts/benchmarks/cm-py-environment-verified-v1.json'
    preflight_path = root / 'artifacts/formal-canonical-preflight-v4/results.json'
    selection, manifest, preflight = map(read, [selection_path, manifest_path, preflight_path])
    targets = selection['selected_modules']
    assert len(targets) == 24 and len({t['project'] for t in targets}) == 12
    assert preflight['selection_sha256'] == sha256(selection_path.read_bytes()).hexdigest()
    def ranking(t):
        return (sha256(('formal-aux-v5:' + t['target_id']).encode()).hexdigest(), t['target_id'])
    auxiliary = []
    for suite in ['CM', 'PY']:
        projects = set()
        for target in sorted((t for t in targets if t['suite'] == suite), key=ranking):
            if target['project'] in projects:
                continue
            auxiliary.append(target)
            projects.add(target['project'])
            if len(projects) == 4:
                break
        assert len(projects) == 4
    assert len({t['project'] for t in auxiliary}) == 8
    guard = {'dry_run_only': True, 'method_lock_required': True, 'protocol_finalization_required': True,
             'status': 'draft_not_method_locked_not_launchable',
             'scope': 'Planning guard requires prospective protocol finalization within existing authorization; no new approval requirement is inferred.',
             'candidate_runtime': '8f8f0a414efac0f02f94f7eb85b155af86517de6', 'campaign': str(root / 'configs/campaign.json')}
    compressor = next(r for r in read(root / 'configs/pilot-extensions-v1.json')['runs'] if r['strategy'] == 'llmlingua2')
    engine, native, expected, reused = [], [], [], []
    core_ids = {}
    identities = {}
    adaptations_path = root / 'artifacts/formal-thonny-compatibility/environment-records.json'
    adaptations = read(adaptations_path)
    for t in targets:
        source = root / t['source_path']
        assert sha256(source.read_bytes()).hexdigest() == t['source_sha256']
        pf = next(r for r in preflight['rows'] if r['target_id'] == t['target_id'])
        assert pf['passed']
        project_root = root / 'artifacts/benchmarks/sources' / t['project'] / t['source_root']
        identities[t['target_id']] = {**t, 'project_root': str(project_root),
                                     'target_file': str(source.relative_to(project_root)),
                                     'python': pf['python'], 'environment': manifest['environments'][t['project']],
                                     'canonical_preflight_checks': pf['checks']}
        if t['project'] == 'thonny':
            identities[t['target_id']].update(
                python=args.thonny_python, environment=adaptations[args.thonny_python],
                prior_environment=manifest['environments'][t['project']],
                canonical_preflight_status='historical pre-adaptation checks; fresh runtime-bound canonical attestation required')

    def add_engine(t, repeat, treatment, strategy, history='reset', support='shared_full', deps='prefetch'):
        identity = identities[t['target_id']]
        values = dict(project_root=identity['project_root'], target_file=identity['target_file'],
                      module_name=t['module'], python=identity['python'], qualname=None,
                      strategy=strategy, history=history, dependencies=deps, support_policy=support,
                      repeat=repeat, budget_label='formal-candidate-v6', model_identity='gpt-6-luna:none',
                      max_calls=12, max_usd=.15, max_tokens=125000, wall_seconds=1800,
                      max_rounds=20, max_stagnation=5)
        if strategy == 'llmlingua2':
            values.update(compression=compressor['compression'], compression_runtime=compressor['compression_runtime'])
        config = RunConfig(**values)
        config.validate()
        values = config_dict(config)
        rid = stable_hash(values)[:24]
        engine.append(values)
        expected.append({'run_id': rid, 'runner_kind': 'engine', 'target_id': t['target_id'],
                         'project': t['project'], 'suite': t['suite'], 'stratum': t['stratum'],
                         'repeat': repeat, 'treatment': treatment, 'config': values})
        return rid

    for t in targets:
        for repeat in range(3):
            for strategy in ['full', 'cfg', 'legacy_backward', 'adaptive']:
                core_ids[t['target_id'], repeat, strategy] = add_engine(t, repeat, 'core-' + strategy, strategy)
    for t in auxiliary:
        for repeat in range(3):
            for strategy in ['full', 'adaptive']:
                retain = add_engine(t, repeat, 'history-' + strategy + '-retain', strategy, history='retain')
                reused.append({'analysis': 'history_2x2', 'target_id': t['target_id'], 'repeat': repeat,
                               'strategy': strategy, 'reset_run_id': core_ids[t['target_id'], repeat, strategy],
                               'retain_run_id': retain})
            add_engine(t, repeat, 'adaptive-native-support', 'adaptive', support='native')
            for mode in ['demand', 'hybrid']:
                add_engine(t, repeat, 'adaptive-' + mode, 'adaptive', deps=mode)
            add_engine(t, repeat, 'static_slice', 'dependency')
            add_engine(t, repeat, 'llmlingua2', 'llmlingua2')
            identity = identities[t['target_id']]
            config = CoverUpConfig(project_root=identity['project_root'], source_dir=identity['project_root'],
                                   python=args.native_python,
                                   module_files=(identity['target_file'],),
                                   source_receipt=str(root / 'artifacts/baselines/coverup-historical/source-receipt.json'),
                                   repeat=repeat, passes=3, timeout=1800, max_concurrency=1,
                                   max_usd=.15, max_calls=12, max_tokens=125000)
            config.validate()
            project = Path(config.project_root)
            hashes = {str(p.relative_to(project)): sha256(p.read_bytes()).hexdigest()
                      for p in sorted(project.rglob('*')) if p.is_file()}
            rid = 'coverup-' + stable_hash({'config': asdict(config), 'source': hashes, 'upstream': UPSTREAM_COMMIT})[:24]
            values = asdict(config)
            native.append(values)
            expected.append({'run_id': rid, 'runner_kind': 'native_coverup', 'target_id': t['target_id'],
                             'project': t['project'], 'suite': t['suite'], 'stratum': t['stratum'],
                             'repeat': repeat, 'treatment': 'native_coverup', 'config': values,
                             'native_project_files': hashes,
                             'environment_readiness': 'common Jedi/Parso adaptation validated; fresh runtime-bound native attestations required',
                             'environment': adaptations[args.native_python]})
            reused.append({'analysis': 'auxiliary_same-budget_reference', 'target_id': t['target_id'], 'repeat': repeat,
                           'full_run_id': core_ids[t['target_id'], repeat, 'full'],
                           'adaptive_run_id': core_ids[t['target_id'], repeat, 'adaptive']})
    assert len(engine) == 456 and len(native) == 24 and len(expected) == 480
    assert len({r['run_id'] for r in expected}) == 480
    def order(r):
        return (sha256(('formal-order-v5:' + r['target_id'] + ':' + str(r['repeat'])).encode()).hexdigest(),
                           sha256(('formal-order-v5:' + r['target_id'] + ':' + str(r['repeat']) + ':' + r['treatment']).encode()).hexdigest())
    expected.sort(key=order)
    engine = [r['config'] for r in expected if r['runner_kind'] == 'engine']
    native = [r['config'] for r in expected if r['runner_kind'] == 'native_coverup']
    output.mkdir(parents=True)
    write(output / 'auxiliary-selection.json', {**guard, 'rule': '4CM+4PY distinct projects; first per-project module in SHA256(formal-aux-v5:+target_id) order; no outcome data', 'modules': auxiliary})
    write(output / 'engine.json', {**guard, 'runs': engine})
    write(output / 'native-coverup.json', {**guard, 'runner_kind': 'native_coverup', 'configs': native,
                                          'guard_warning': 'Native CLI consumes flags; use guard-aware runtime.formal dispatcher only after external freeze finalization. Never unwrap draft automatically.',
                                          'canonical_replay_bridge': 'implemented_separate_poststep; final-runtime readiness attestation pending'})
    write(output / 'expected.json', {**guard, 'expected_run_count': 480, 'engine_run_count': 456, 'native_run_count': 24,
                                     'sum_usd_ceilings': 72, 'sum_call_ceilings': 5760, 'sum_token_ceilings': 60000000,
                                     'order_rule': 'SHA256(formal-order-v5:+target_id+:+repeat) block; then SHA256(block_string+:+treatment)',
                                     'runs': expected, 'reuse': reused, 'target_metadata': identities,
                                     'provenance': {str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest() for p in
                                                    [selection_path, manifest_path, preflight_path, adaptations_path, Path(__file__), root/'configs/pilot-extensions-v1.json']}})
    print(json.dumps({'output': str(output), 'engine': len(engine), 'native': len(native), 'unique_ids': len(expected),
                      'auxiliary': [t['target_id'] for t in auxiliary]}, indent=2))


if __name__ == '__main__':
    main()
