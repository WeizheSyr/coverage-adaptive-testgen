import copy
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    'analysis_bundle', Path(__file__).parents[1]/'scripts/verify-formal-analysis-bundle.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture(tmp_path):
    names = {*module.ENTRYPOINTS.values(), *module.TESTS,
             'scripts/verify-formal-analysis-bundle.py', 'src/adaptive_testgen/example.py'}
    files = {}
    for name in names:
        path = tmp_path/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('# frozen test fixture\n')
        files[name] = module.file_hash(path)
    runtime = {'commit': 'a'*40, 'dirty': False,
               'source_files': {'src/adaptive_testgen/example.py': files['src/adaptive_testgen/example.py']}}
    bundle = {'schema_version': 1, 'scope': 'formal648_analysis_implementation',
              'runtime': copy.deepcopy(runtime), 'entrypoints': dict(module.ENTRYPOINTS),
              'tests': list(module.TESTS), 'files': dict(files),
              'bootstrap': {'draws': 20000, 'seed': 20270901, 'generator': 'PCG64',
                            'main_projects': 12, 'auxiliary_projects': 8},
              'population': {'total': 648, 'engine': 576, 'native': 72,
                             'native_pairs': 72, 'control_edges': 456}}
    return bundle, runtime, files


def test_complete_implementation_contract(tmp_path):
    bundle, runtime, files = fixture(tmp_path)
    module.validate_contract(bundle, tmp_path, runtime, files)


@pytest.mark.parametrize('change', ['dirty', 'runtime', 'role', 'test', 'inventory',
                                   'source', 'bootstrap', 'population', 'missing_file'])
def test_incomplete_or_changed_implementation_rejected(tmp_path, change):
    bundle, runtime, files = fixture(tmp_path)
    if change == 'dirty':
        runtime['dirty'] = bundle['runtime']['dirty'] = True
    elif change == 'runtime':
        runtime['commit'] = 'b'*40
    elif change == 'role':
        bundle['entrypoints'].pop('normalize')
    elif change == 'test':
        bundle['tests'].pop()
    elif change == 'inventory':
        files['scripts/unbound-helper.py'] = 'c'*64
    elif change == 'source':
        runtime['source_files']['src/adaptive_testgen/example.py'] = 'c'*64
        bundle['runtime'] = copy.deepcopy(runtime)
    elif change == 'bootstrap':
        bundle['bootstrap']['draws'] = 100
    elif change == 'population':
        bundle['population']['total'] = 480
    elif change == 'missing_file':
        (tmp_path/module.ENTRYPOINTS['normalize']).unlink()
    with pytest.raises(ValueError):
        module.validate_contract(bundle, tmp_path, runtime, files)


@pytest.mark.parametrize('change', ['none', 'missing_file', 'skipped', 'empty'])
def test_junit_requires_all_files_and_no_skips(tmp_path, change):
    names = module.TESTS if change != 'missing_file' else module.TESTS[:1]
    cases = ''.join(f'<testcase classname="tests.{Path(name).stem}" name="test_example"/>'
                    for name in names)
    path = tmp_path/'pytest.xml'
    path.write_text(f'<testsuites><testsuite tests="{0 if change == "empty" else len(names)}" '
                    f'skipped="{int(change == "skipped")}">{cases}</testsuite></testsuites>')
    if change == 'none':
        module.validate_junit(path)
    else:
        with pytest.raises(ValueError):
            module.validate_junit(path)
