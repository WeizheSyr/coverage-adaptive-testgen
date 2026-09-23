#!/usr/bin/env python3
"""Fresh formal import/measurement attestations; never construct a model or use a ledger."""
from __future__ import annotations

import argparse
import importlib
import json
import shutil
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any


def file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def write_new(path: Path, value: Any) -> None:
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def import_fixture(module: str, target: Path, source_hash: str, *, deferred: bool = False) -> str:
    code = ("import importlib\nfrom pathlib import Path\nfrom hashlib import sha256\n\n"
            "def test_selected_source_identity():\n"
            f"    mod = importlib.import_module({module!r})\n"
            "    actual = Path(mod.__file__).resolve()\n"
            f"    assert actual == Path({str(target)!r})\n"
            f"    assert sha256(actual.read_bytes()).hexdigest() == {source_hash!r}\n")
    if deferred:
        code += ('\ndef test_deferred_dependencies():\n'
                 '    import jedi.parser_utils\n    import parso.python.tree\n'
                 '    import thonny.jedi_utils as selected\n'
                 '    assert selected.parse_source("x = 1\\n") is not None\n')
    return code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True, type=Path)
    parser.add_argument('--runtime-receipt', required=True, type=Path)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    runtime, output = args.runtime.resolve(strict=True), args.output.resolve()
    if output.exists():
        raise FileExistsError('Preserve previous attempts; choose a fresh output directory')
    if output.is_relative_to(runtime):
        raise ValueError('Evidence output must be outside clean frozen runtime')
    sys.path.insert(0, str(runtime / 'src'))
    engine = importlib.import_module('adaptive_testgen.generation.engine')
    formal = importlib.import_module('adaptive_testgen.runtime.formal')
    execution = importlib.import_module('adaptive_testgen.execution')
    sandbox = importlib.import_module('adaptive_testgen.baselines.coverup_sandbox')
    schema = importlib.import_module('adaptive_testgen.schema')
    if not Path(engine.__file__).resolve().is_relative_to(runtime / 'src'):
        raise ValueError('Imported runtime differs from requested frozen tree')
    expected_receipt = json.loads(args.runtime_receipt.read_text())
    expected_runtime = expected_receipt.get('runtime', expected_receipt)
    provenance = engine.code_provenance()
    if (provenance['dirty'] or expected_runtime.get('dirty') is not False
            or provenance['commit'] != expected_runtime['commit']
            or provenance['source_files'] != expected_runtime['source_files']):
        raise ValueError('Runtime must match a clean commit/source-files receipt')
    manifest = json.loads(args.manifest.read_text())
    rows = manifest['runs']
    if len(rows) != 480 or len({row['run_id'] for row in rows}) != 480:
        raise ValueError('Expected complete fixed 480-cell master manifest')
    cells: dict[tuple[str, str, str, str], list[dict[str, Any]]] = {}
    for row in rows:
        cfg = row['config']
        root = Path(cfg['project_root']).resolve(strict=True)
        if output.is_relative_to(root):
            raise ValueError('Evidence must be outside every SUT project')
        kind = row['runner_kind']
        if kind == 'engine':
            target = cfg['target_file']
        elif kind == 'native_coverup' and len(cfg['module_files']) == 1:
            target = cfg['module_files'][0]
        else:
            raise ValueError('Unsupported preflight target/runner scope')
        path = (root / target).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError('Target escapes original project')
        selected = manifest['target_metadata'][row['target_id']]
        if (selected['source_sha256'] != file_hash(path)
                or Path(selected['project_root']).resolve() != root
                or selected['target_file'] != target):
            raise ValueError('Selected manifest source identity changed')
        cells.setdefault((kind, str(root), target, cfg['python']), []).append(row)
    if (sum(k[0] == 'engine' for k in cells) != 24
            or sum(k[0] == 'native_coverup' for k in cells) != 8):
        raise ValueError('Expected exactly 24 engine and 8 native environment/target cells')
    targets = {row['target_id']: row['config']['module_name'] for row in rows
               if row['runner_kind'] == 'engine'}
    projects = {root: engine.project_hashes(Path(root)) for _, root, _, _ in cells}
    environments = {python: formal.environment_fingerprint(python) for _, _, _, python in cells}
    output.mkdir(parents=True)
    evidence_base = {str(p.resolve()): file_hash(p) for p in
                     [args.manifest, args.runtime_receipt, Path(__file__)]}
    summary: dict[str, Any] = {'schema_version': 1, 'api_calls': 0, 'generated_tests': 0,
                              'runtime': provenance, 'manifest_sha256': file_hash(args.manifest),
                              'projects': projects, 'environments': environments,
                              'preflights': {}, 'rows': [], 'passed': False}
    pending_attestations = []
    for index, ((kind, root_str, target, python), matching) in enumerate(sorted(cells.items())):
        root = Path(root_str)
        target_ids = {r['target_id'] for r in matching}
        if len(target_ids) != 1:
            raise ValueError('Different target identities claim same execution cell')
        target_id = next(iter(target_ids))
        module = targets[target_id]
        work = output / f'{index:02d}-{kind}'
        work.mkdir()
        source_hash = file_hash(root / target)
        details: dict[str, Any] = {'runner_kind': kind, 'target_id': target_id,
                                   'project_root': root_str, 'target_file': target,
                                   'python': python, 'source_sha256': source_hash,
                                   'passed': False}
        raw_evidence = {}
        try:
            if kind == 'engine':
                runner = execution.Runner(root, python, timeout=90, backend='bubblewrap')
                empty = runner.run({}, [target])
                code = import_fixture(module, Path('/project') / target, source_hash, deferred=module == 'thonny.jedi_utils')
                (work / 'test_import.py').write_text(code)
                raw_evidence[str(work / 'test_import.py')] = file_hash(work / 'test_import.py')
                imported = runner.run({'test_import.py': code}, [target])
                checks = {'empty': empty.outcome == 'no_tests' and not empty.coverage.covered,
                          'import': imported.outcome == 'passed',
                          'same_universe': empty.coverage.universe == imported.coverage.universe,
                          'canonical_schema': all(x.details.get('measurement_schema') == 'canonical-source-v2'
                                                  for x in (empty, imported)),
                          'source_unchanged': all(x.details.get('source_unchanged') is True
                                                  for x in (empty, imported))}
                details.update(empty=empty.to_dict(), imported=imported.to_dict(), checks=checks,
                               universe=empty.to_dict()['coverage']['universe'], passed=all(checks.values()))
            else:
                # Copy original source for imports, then mount the copy read-only using native sandbox.
                copied = work / 'project'
                shutil.copytree(root, copied, ignore=shutil.ignore_patterns(
                    '.git', '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache', '.venv', 'artifacts', '.env*'))
                if engine.project_hashes(copied) != projects[root_str]:
                    raise ValueError('Native copied original project identity differs')
                fixtures = work / 'fixtures'
                fixtures.mkdir()
                code = import_fixture(module, copied / target, source_hash, deferred=module == 'thonny.jedi_utils')
                test = fixtures / 'test_import.py'
                test.write_text(code)
                (fixtures / 'pytest.ini').write_text('[pytest]\n')
                native_coverage = fixtures / 'coverage.json'
                native_coverage.touch()
                command = [python, '-m', 'slipcover', '--branch', '--source', str(copied),
                           '--json', '--out', str(native_coverage), '-m', 'pytest', '-q', '--noconftest',
                           '-p', 'no:cacheprovider', '-c', str(fixtures / 'pytest.ini'), str(test)]
                result = sandbox.sandbox_command(command, project_root=copied, tests_dir=fixtures,
                                                 python=python, timeout=90)
                measured = json.loads(native_coverage.read_text())
                raw_evidence = {str(p): file_hash(p) for p in [test, fixtures / 'pytest.ini', native_coverage]}
                present = any(Path(name).as_posix() == target or Path(name).resolve() == copied / target for name in measured.get('files', {}))
                checks = {'import': result.returncode == 0, 'coverage_written': native_coverage.stat().st_size > 0, 'target_in_coverage': present,
                          'copied_source_unchanged': engine.project_hashes(copied) == projects[root_str]}
                details.update(command=command, returncode=result.returncode,
                               stdout=result.stdout.decode(errors='replace'), checks=checks,
                               passed=all(checks.values()), canonical_measurement=False)
            if engine.project_hashes(root) != projects[root_str]:
                raise ValueError('Original project changed during preflight')
        except Exception as error:
            details.update(passed=False, error_type=type(error).__name__, error=str(error))
        evidence = work / 'evidence.json'
        write_new(evidence, details)
        summary['rows'].append({'path': str(evidence), 'sha256': file_hash(evidence),
                                'target_id': target_id, 'runner_kind': kind, 'passed': details['passed']})
        # These normalized fields exactly match runtime.formal.validate.
        attestation = {'schema_version': 1, 'passed': details['passed'], 'runner_kind': kind,
                       'target_id': target_id, 'environment_fingerprint': environments[python],
                       'project_fingerprint': schema.stable_hash(projects[root_str]),
                       'runtime_commit': provenance['commit'], 'source_sha256': source_hash,
                       'evidence_files': {**evidence_base, **raw_evidence, str(evidence): file_hash(evidence)}}
        attestation_path = work / 'attestation.json'
        pending_attestations.append((attestation_path, attestation, matching))
        print(json.dumps(summary['rows'][-1]), flush=True)
    unchanged = (engine.code_provenance() == provenance
                 and all(engine.project_hashes(Path(root)) == hashes for root, hashes in projects.items())
                 and all(formal.environment_fingerprint(python) == value for python, value in environments.items())
                 and all(file_hash(Path(path)) == value for path, value in evidence_base.items()))
    for path, attestation, matching in pending_attestations:
        attestation['passed'] = attestation['passed'] and unchanged
        write_new(path, attestation)
        for row in matching:
            summary['preflights'][row['run_id']] = {'path': str(path), 'sha256': file_hash(path)}
    summary['identities_unchanged'] = unchanged
    summary['passed'] = unchanged and len(summary['preflights']) == 480 and all(r['passed'] for r in summary['rows'])
    write_new(output / 'preflight-index.json', summary)
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
