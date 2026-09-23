#!/usr/bin/env python3
"""Verify the frozen formal analysis implementation; never a post-run outcome proof."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ENTRYPOINTS = {
    'primary': 'scripts/analyze-formal-paired-coverage.py',
    'controls': 'scripts/formal-control-statistics.py',
    'normalize': 'scripts/normalize-formal-engine-results.py',
    'orchestrator': 'scripts/analyze-formal-paired.py',
    'statistics': 'scripts/formal-paired-statistics.py',
}
TESTS = (
    'tests/test_formal_paired_coverage.py',
    'tests/test_formal_control_statistics.py',
    'tests/test_formal_engine_results.py',
    'tests/test_formal_paired_orchestrator.py',
    'tests/test_formal_paired_statistics.py',
    'tests/test_formal_analysis_bundle.py',
)


def require(value: bool, message: str) -> None:
    if not value:
        raise ValueError(message)


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(root: Path) -> dict[str, str]:
    """Bind all tracked Python implementation/tests, including transitive helpers."""
    paths = subprocess.check_output(
        ['git', '-C', str(root), 'ls-files', '-z', 'src', 'scripts', 'tests'],
    ).decode().split('\0')
    return {name: file_hash(root/name) for name in paths if name.endswith('.py')}


def validate_contract(bundle: dict[str, Any], root: Path,
                      actual_runtime: dict[str, Any], actual_files: dict[str, str]) -> None:
    require(bundle['schema_version'] == 1 and bundle['scope'] == 'formal648_analysis_implementation',
            'Wrong implementation bundle scope')
    require(bundle['runtime'] == actual_runtime and actual_runtime['dirty'] is False,
            'Analysis runtime is dirty or differs')
    require(bundle['entrypoints'] == ENTRYPOINTS and bundle['tests'] == list(TESTS),
            'Incomplete analysis roles or verification scope')
    require(bundle['files'] == actual_files, 'Tracked analysis implementation inventory differs')
    for name in (*ENTRYPOINTS.values(), *TESTS, 'scripts/verify-formal-analysis-bundle.py'):
        require(name in actual_files and (root/name).is_file(), 'Missing frozen component: '+name)
    require(all(name in actual_files and actual_files[name] == value
                for name, value in actual_runtime['source_files'].items()),
            'Runtime package not bound to implementation inventory')
    require(bundle['bootstrap'] == {'draws': 20000, 'seed': 20270901, 'generator': 'PCG64',
                                   'main_projects': 12, 'auxiliary_projects': 8},
            'Bootstrap contract differs')
    require(bundle['population'] == {'total': 648, 'engine': 576, 'native': 72,
                                    'native_pairs': 72, 'control_edges': 456},
            'Formal population differs')


def validate_junit(path: Path) -> None:
    suites = ET.parse(path).getroot().findall('testsuite')
    require(bool(suites) and sum(int(s.attrib['tests']) for s in suites) > 0 and
            all(int(s.attrib.get(key, '0')) == 0 for s in suites
                for key in ('failures', 'errors', 'skipped')),
            'Formal analysis verification has missing, failed or skipped tests')
    classes = [case.attrib.get('classname', '').split('.')
               for suite in suites for case in suite.findall('testcase')]
    require(all(any(Path(name).stem in parts for parts in classes) for name in TESTS),
            'JUnit does not cover every frozen test file')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    require(not args.output.exists(), 'Refuse verification overwrite')
    require(not any(n == 'adaptive_testgen' or n.startswith('adaptive_testgen.') for n in sys.modules),
            'Analysis package must be imported from frozen runtime')
    sys.path.insert(0, str(root/'src'))
    from adaptive_testgen.generation.engine import code_provenance
    bundle_hash = file_hash(args.bundle)
    bundle = json.loads(args.bundle.read_text())
    before = inventory(root)
    validate_contract(bundle, root, code_provenance(), before)
    args.output.mkdir(parents=True, exist_ok=False)
    junit = args.output.resolve()/'pytest.xml'
    command = [sys.executable, '-m', 'pytest', '-o', 'addopts=', '-q', '-ra',
               '--junitxml', str(junit), *TESTS]
    env = dict(os.environ, PYTHONPATH=str(root/'src'), PYTHONDONTWRITEBYTECODE='1',
               PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    # Tests are offline. Do not forward live provider credentials to verification.
    for key in tuple(env):
        if key.endswith('_API_KEY') or key in (
                'OPENAI_ORG_ID', 'OPENAI_PROJECT_ID', 'PYTEST_ADDOPTS', 'PYTEST_PLUGINS'):
            env.pop(key)
    with (args.output/'pytest.log').open('w') as log:
        completed = subprocess.run(command, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
    require(completed.returncode == 0, 'Formal analysis tests failed; preserved pytest.log')
    validate_junit(junit)
    validate_contract(bundle, root, code_provenance(), inventory(root))
    require(file_hash(args.bundle) == bundle_hash, 'Bundle changed during verification')
    receipt = {'schema_version': 1, 'status': 'implementation_verified',
               'scope': bundle['scope'], 'runtime': bundle['runtime'],
               'bundle': {'path': str(args.bundle.resolve()), 'sha256': bundle_hash},
               'command': command, 'exit_code': completed.returncode,
               'log': {'path': str((args.output/'pytest.log').resolve()),
                       'sha256': file_hash(args.output/'pytest.log')},
               'junit': {'path': str(junit), 'sha256': file_hash(junit)},
               'api_calls': 0, 'ledger_writes': 0,
               'formal_outcomes_verified': False}
    (args.output/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')


if __name__ == '__main__':
    main()
