#!/usr/bin/env python3
"""Assemble formal preflight by verified source-equivalent reuse; no SUT/API runs."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any


def require(value: bool, message: str) -> None:
    if not value:
        raise ValueError(message)


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> Any:
    return json.loads(path.read_text())


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def helper(runtime: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location('assembly_' + name.replace('-', '_'), runtime/'scripts'/f'{name}.py')
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Evidence:
    """Union all declared transitive hash maps, checking conflicts and actual bytes."""
    def __init__(self) -> None:
        self.files: dict[str, str] = {}
        self.scanned: set[str] = set()

    def bind(self, name: str | Path, expected: str | None = None) -> Path:
        path = Path(name)
        require(path.is_absolute(), 'Evidence path must be absolute')
        path = path.resolve(strict=True)
        actual = file_hash(path)
        require(expected is None or actual == expected, 'Changed evidence: ' + str(path))
        require(str(path) not in self.files or self.files[str(path)] == actual, 'Conflicting evidence hash')
        self.files[str(path)] = actual
        if str(path) not in self.scanned and path.suffix == '.json':
            self.scanned.add(str(path))
            self.walk(read(path))
        return path

    def walk(self, value: Any) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if key in ('evidence_hashes', 'evidence_files', 'input_hashes', 'provenance') and isinstance(child, dict):
                    for path, sha in child.items():
                        if isinstance(path, str) and Path(path).is_absolute() and isinstance(sha, str) and len(sha) == 64:
                            self.bind(path, sha)
                self.walk(child)
        elif isinstance(value, list):
            for child in value:
                self.walk(child)

    def finish(self) -> dict[str, str]:
        for path, sha in self.files.items():
            require(file_hash(Path(path)) == sha, 'Evidence changed during assembly')
        return dict(self.files)


def source_equivalent(current: dict[str, Any], previous: dict[str, Any]) -> None:
    require(current.get('dirty') is False and previous.get('dirty') is False and
            len(current.get('commit', '')) == len(previous.get('commit', '')) == 40 and
            len(current.get('source_files', {})) == 49 and
            current['source_files'] == previous.get('source_files'),
            'Preflight reuse requires identical clean 49-source implementation')


def target_rows(rows: list[dict[str, Any]], targets: dict[str, Any], label: str) -> dict[str, Any]:
    indexed = {r['target_id']: r for r in rows}
    require(len(rows) == len(indexed) == 24 and set(indexed) == set(targets), 'Incomplete ' + label + ' target population')
    for tid, row in indexed.items():
        target = targets[tid]
        require(row.get('passed') is True and all(row[k] == target[k] for k in ('project_root', 'target_file')),
                'Failed or mismatched ' + label + ' target')
    return indexed


def import_project_inventory(targets: dict[str, Any], imports: dict[str, Any]) -> dict[str, Any]:
    """Import proof keys are project names; engine proof keys are absolute roots."""
    names: dict[str, str] = {}
    for target in targets.values():
        name, root = target['project'], target['project_root']
        require(name not in names or names[name] == root, 'Ambiguous project name/root mapping')
        names[name] = root
    require(len(set(names.values())) == len(names), 'Multiple project names alias one root')
    require(set(imports['projects']) == set(names), 'Import project inventory population differs')
    for row in imports['rows']:
        require(row['project'] in names and row['project_root'] == names[row['project']],
                'Import row project/root differs')
    return {root: imports['projects'][name] for name, root in names.items()}


def capacity_population(expected: dict[str, Any], proof: dict[str, Any], canonicalize: Any) -> None:
    plans = {r['run_id']: r for r in expected['runs'] if r['runner_kind'] == 'engine'}
    require(len(plans) == 576 and len(proof['rows']) == proof['distinct_settings'] == 192,
            'Wrong engine capacity population')
    seen: set[str] = set()
    for row in proof['rows']:
        require(row.get('passed') is True and row['checks'] and all(v is True for v in row['checks'].values()),
                'Failed engine initial capacity')
        base = canonicalize(row['config'])
        require(base == row['config'] and base['repeat'] == 0 and digest({k: v for k, v in base.items() if k != 'repeat'}) == row['setting_id'],
                'Capacity setting identity differs')
        ids = row['run_ids']
        require(len(ids) == len(set(ids)) == 3 and not (seen & set(ids)), 'Duplicate/missing capacity repeat')
        require({plans[r]['repeat'] for r in ids} == {0, 1, 2}, 'Wrong capacity repeats')
        for rid in ids:
            plan = plans[rid]
            config = canonicalize(plan['config'])
            require(digest(config)[:24] == rid and dict(config, repeat=0) == base
                    and plan['target_id'] == row['target_id'] and plan['treatment'] == row['treatment'],
                    'Capacity does not bind exact engine configuration/ID')
        seen.update(ids)
    require(seen == set(plans), 'Missing engine capacity run')


def validate_payload(row: dict[str, Any], payload_file: dict[str, Any], prices: dict[str, Any]) -> None:
    payload = payload_file['payload']
    require(payload_file['config'] == row['config'] and payload_file['run_ids'] == row['run_ids'], 'Payload settings differ')
    require(payload['model'] == 'gpt-6-luna' and payload['reasoning'] == {'effort': 'none'}
            and payload['max_output_tokens'] == 2048 and payload['temperature'] == 0 and payload['store'] is False,
            'Wrong capacity model/decoding')
    serialized = json.dumps(payload, ensure_ascii=False).encode()
    ib = len(serialized) + 512
    total = ib + 2048
    usd = (ib * max(prices['input_per_million'], prices['cache_write_per_million']) + 2048 * prices['output_per_million']) / 1e6
    require(row['payload_sha256'] == digest(payload) and row['serialized_payload_sha256'] == hashlib.sha256(serialized).hexdigest()
            and row['input_byte_bound'] == ib and row['output_bound'] == 2048 and row['total_initial_reservation'] == total
            and row['reserved_usd'] == usd, 'Payload hash or reservation arithmetic differs')
    config = row['config']
    require(ib <= 272000 and total <= 200000 and total <= config['max_tokens'] == 125000
            and usd <= config['max_usd'] == .15 and config['max_calls'] == 12, 'Initial payload exceeds formal caps')


def validate_native_suite(canonical: dict[str, Any], artifact_path: Path,
                          canonical_path: Path, inspected: dict[str, Any], evidence: Evidence) -> None:
    # Native candidate-level accepted_count is intentionally NA. Actual persisted
    # suite content, not a fabricated candidate count, establishes nonempty admission.
    origin = canonical['original_native_artifact']
    require(Path(origin['path']).resolve() == artifact_path.resolve()
            and origin['sha256'] == file_hash(artifact_path), 'Canonical replay belongs to another native artifact')
    suite_path = canonical_path.with_name('accepted_suite.json').resolve()
    require(str(suite_path) in evidence.files, 'Canonical accepted suite is not hash-bound')
    suite = read(suite_path)
    require(bool(inspected['suite']) and suite == inspected['suite']
            and len(canonical['native_accepted_test_files']) == len(set(canonical['native_accepted_test_files']))
            and set(canonical['native_accepted_test_files']) == set(suite),
            'Canonical/native accepted suite differs or is empty')


def assemble(args: argparse.Namespace) -> dict[str, Any]:
    require(not args.output.exists(), 'Refuse preflight overwrite')
    runtime = args.runtime.resolve(strict=True)
    require(not any(n == 'adaptive_testgen' or n.startswith('adaptive_testgen.') for n in sys.modules),
            'Runtime must be imported fresh')
    helper(runtime, 'run-fair-batch').validate_runtime(runtime, args.expected_commit)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(runtime/'src'))
    from adaptive_testgen.baselines.coverup import UPSTREAM_COMMIT
    from adaptive_testgen.evaluation.coverup_replay import inspect_native
    from adaptive_testgen.evaluation.paired_bounds import universe_hash
    from adaptive_testgen.generation.engine import (
        RunConfig,
        code_provenance,
        config_dict,
        project_hashes,
    )
    from adaptive_testgen.runtime.formal import environment_fingerprint
    current = code_provenance()
    require(current['commit'] == args.expected_commit, 'Wrong loaded runtime')
    evidence = Evidence()
    inputs = {name: evidence.bind(getattr(args, name).resolve()) for name in
              ('expected', 'fresh_decision', 'native_acceptance', 'engine_capacity', 'native_import')}
    expected, acceptance, capacity, imports = (read(inputs[k]) for k in
                                               ('expected', 'native_acceptance', 'engine_capacity', 'native_import'))
    require(expected.get('identity_complete') is True and expected['expected_run_count'] == 648 and
            expected['engine_run_count'] == 576 and expected['native_run_count'] == 72 and
            len(expected['runs']) == 648 and len({r['run_id'] for r in expected['runs']}) == 648,
            'Require complete exact 648 matrix')
    decision = helper(runtime, 'verify-fresh-paired-decision').verify_receipt(inputs['fresh_decision'])
    require(decision['passed'] is True, 'Fresh validation not verified')
    for path, sha in decision['evidence_files'].items():
        evidence.bind(path, sha)
    source_equivalent(current, decision['fresh_runtime'])
    for old in (acceptance, capacity, imports):
        require(old.get('passed') is True and old.get('api_calls') == 0, 'Old preflight failed or paid')
        source_equivalent(current, old['runtime'])
    targets = expected['target_metadata']
    require(len(targets) == 24 and len({t['project'] for t in targets.values()}) == 12, 'Wrong fixed targets')
    ar = target_rows(acceptance['rows'], targets, 'native acceptance')
    ir = target_rows(imports['rows'], targets, 'native import')
    capacity_population(expected, capacity, lambda c: config_dict(RunConfig(**c)))
    projects = {p: project_hashes(Path(p)) for p in {t['project_root'] for t in targets.values()}}
    require(projects == capacity['projects'] == import_project_inventory(targets, imports), 'Project inventory drift')
    for tid, target in targets.items():
        require(expected['source_inventory'][tid] == projects[target['project_root']], 'Matrix source inventory drift')
        require(file_hash(Path(target['project_root'])/target['target_file']) == target['source_sha256'], 'Target source changed')
    environments = {p: environment_fingerprint(p) for p in {t['python'] for t in targets.values()}}
    require(environments == capacity['environments'], 'Canonical environment drift')
    native_configs = [r for r in expected['runs'] if r['runner_kind'] == 'native_coverup']
    require(len(native_configs) == 72, 'Wrong native population')
    native_envs = {r['config']['python']: environment_fingerprint(r['config']['python']) for r in native_configs}
    require(native_envs == {imports['native_python']: imports['native_environment_fingerprint']}, 'Native environment drift')
    compressor_envs = {p: environment_fingerprint(p) for p in capacity['compressor_environments']}
    require(compressor_envs == capacity['compressor_environments'], 'Compressor environment drift')
    legacy = helper(runtime, 'compare-native-coverup')
    universes = {}
    for tid, target in targets.items():
        a, i = ar[tid], ir[tid]
        require(i['source_unchanged'] is True and i['returncode'] == 0 and i['source_sha256'] == target['source_sha256'],
                'Native import source or execution failed')
        require(a['canonical_python'] == target['python'] and a['native_python'] == i['python']
                and a['capacity']['passed'] is True and all(v is True for v in a['capacity']['checks'].values()),
                'Native target environment/capacity differs')
        for key in ('native_artifact', 'canonical_result'):
            require(str(Path(a[key]).resolve()) in evidence.files, 'Native raw evidence is not hash-bound')
        inspected = inspect_native(Path(a['native_artifact']))
        native = inspected['native']
        canonical = read(Path(a['canonical_result']))
        validate_native_suite(canonical, Path(a['native_artifact']), Path(a['canonical_result']), inspected, evidence)
        require(native['upstream_commit'] == UPSTREAM_COMMIT and native['generated_tests'] and
                native['config']['python'] == a['native_python'], 'Native acceptance source/environment mismatch')
        target_native = [r for r in native_configs if r['target_id'] == tid]
        require(len(target_native) == 3 and {p['repeat'] for p in target_native} == {0, 1, 2}, 'Native repeat population differs')
        for plan in target_native:
            nc = plan['config']
            require(plan['run_id'] == 'coverup-' + digest({'config': nc, 'source': native['source_hashes'], 'upstream': UPSTREAM_COMMIT})[:24], 'Native planned identity differs')
            require(nc['python'] == a['native_python'] and nc['source_dir'] == native['config']['source_dir']
                    and nc['module_files'] == [target['target_file']] and nc['project_root'] == target['project_root'],
                    'Formal native scope differs from accepted import scope')
        receipt = evidence.bind(native['config']['source_receipt'], native['upstream_receipt_sha256'])
        require(read(receipt)['commit'] == UPSTREAM_COMMIT, 'Upstream receipt mismatch')
        legacy.validate_endpoint(canonical)
        require(canonical['valid'] is True and
                canonical['config']['target_file'] == target['target_file'] and
                canonical['config']['project_root'] == target['project_root'] and
                canonical['config']['python'] == target['python'] and
                canonical['fingerprints']['project'] == projects[target['project_root']] and
                canonical['fingerprints']['environment'] == environments[target['python']], 'Canonical accepted-suite proof differs')
        source_equivalent(current, canonical['evaluation_provenance']['generator'])
        empty_path = Path(a['native_artifact']).parent.parent/'canonical-empty.json'
        require(str(empty_path.resolve()) in evidence.files, 'Initial canonical proof not bound')
        empty = read(empty_path)
        require(empty['outcome'] == 'no_tests' and not empty['coverage']['covered'], 'Initial proof is not empty')
        universes[tid] = universe_hash(canonical['coverage'])
        require(universes[tid] == universe_hash(empty['coverage']), 'Capacity original universe differs from canonical replay')
        require(universes[tid] == universe_hash(canonical['initial_coverage']), 'Initial/final canonical universe mismatch')
    for row in capacity['rows']:
        target = targets[row['target_id']]
        require(row['source_sha256'] == target['source_sha256'] and
                row['environment_fingerprint'] == environments[target['python']], 'Capacity identity drift')
        payload_path = evidence.bind(row['payload_file'], row['payload_file_sha256'])
        validate_payload(row, read(payload_path), capacity['prices'])
    # Final identity check brackets all reads, without running SUT or provider code.
    require(code_provenance() == current and all(project_hashes(Path(p)) == h for p, h in projects.items()), 'Source changed during assembly')
    require(all(environment_fingerprint(p) == h for p, h in (environments | native_envs | compressor_envs).items()), 'Environment changed during assembly')
    evidence.bind(Path(__file__).resolve())
    for name, sha in current['source_files'].items():
        evidence.bind(runtime/name, sha)
    result = {'schema_version': 1, 'passed': True, 'runtime': current,
              'expected_sha256': file_hash(inputs['expected']), 'ordered_run_ids': [r['run_id'] for r in expected['runs']],
              'projects': projects, 'environments': environments, 'native_environments': native_envs,
              'compressor_environments': compressor_envs, 'module_universe_hashes': universes,
              'evidence_hashes': evidence.finish(), 'api_calls': 0, 'sut_executions': 0, 'ledger_writes': 0,
              'reuse_policy': 'source_equivalence_49_files_v1; historical executions retain original runtime and are not reruns',
              'reused_evidence': {k: {'path': str(inputs[k]), 'sha256': file_hash(inputs[k]), 'runtime': old['runtime']}
                                  for k, old in [('native_acceptance', acceptance), ('engine_capacity', capacity), ('native_import', imports)]},
              'scope': '24 imports/native accepted handwritten suites plus canonical stable replay;192 initial engine payloads only; not future request capacity or outcomes'}
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output/'result.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('runtime', 'expected', 'fresh-decision', 'native-acceptance', 'engine-capacity', 'native-import', 'output'):
        parser.add_argument('--'+name, required=True, type=Path)
    parser.add_argument('--expected-commit', required=True)
    result = assemble(parser.parse_args())
    print(json.dumps({'passed': result['passed'], 'runs': len(result['ordered_run_ids']), 'evidence_files': len(result['evidence_hashes'])}))


if __name__ == '__main__':
    main()
