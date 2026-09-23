"""Static project bindings and exact assignment evidence; never import the SUT."""
import json

import pytest

from adaptive_testgen.context.dependencies import StaticDependencyProvider


def project(tmp_path, files):
    for name, code in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code)
    return StaticDependencyProvider(tmp_path)


def test_wildcard_preserves_mapping_regex_flags_and_local_prerequisites(tmp_path):
    provider = project(tmp_path, {
        'pkg/__init__.py': '',
        'pkg/rules.py': "import re\nRAW = r'[a-z]+'\nFLAGS = re.IGNORECASE\nEMAIL = re.compile(RAW, FLAGS)\nCARDS = {'VISA': re.compile(r'^4[0-9]+$'), 'OTHER': re.compile(r'^5') }\n",
        'pkg/main.py': 'from .rules import *\ndef f(x):\n    return EMAIL.match(x) or CARDS["VISA"].match(x)\n',
    })
    bundle = provider.provide('pkg.main', 'f')
    assert {r.symbol for r in bundle.records} == {'EMAIL', 'CARDS'}
    assert not bundle.missing
    email = next(r for r in bundle.records if r.symbol == 'EMAIL')
    evidence = '\n'.join(str(r['source']) for r in email.assignment_evidence)
    assert 'import re' in evidence and "RAW = r'[a-z]+'" in evidence
    assert 'FLAGS = re.IGNORECASE' in evidence and 'EMAIL = re.compile(RAW, FLAGS)' in evidence
    assert not email.assignment_unresolved
    assert "'VISA': re.compile" in bundle.text
    assert 'assignment_evidence' in json.loads(bundle.text)['records'][0]


@pytest.mark.parametrize('exports, expected', [('', {'PUBLIC'}), ("__all__ = ['PUBLIC', '_PRIVATE']\n", {'PUBLIC', '_PRIVATE'})])
def test_static_exports_and_private_defaults(tmp_path, exports, expected):
    provider = project(tmp_path, {'defs.py': "PUBLIC = 1\n_PRIVATE = 2\n"+exports,
                                  'main.py':'from defs import *\ndef f(): return PUBLIC, _PRIVATE\n'})
    bundle = provider.provide('main', 'f')
    assert {r.symbol for r in bundle.records} == expected


def test_import_order_and_parameter_local_shadowing(tmp_path):
    provider = project(tmp_path, {'a.py':'VALUE = 1\n','b.py':'VALUE = 2\n',
        'main.py':'from a import *\nfrom b import VALUE\ndef f(VALUE): return VALUE\ndef g(): return VALUE\ndef h():\n    VALUE = 3\n    return VALUE\n'})
    assert not provider.provide('main','f').records
    assert not provider.provide('main','h').records
    assert provider.provide('main','g').records[0].path == 'b.py'
    (tmp_path/'main.py').write_text('from a import VALUE\nfrom b import *\nVALUE = 9\ndef g(): return VALUE\n')
    assert provider.provide('main','g').records[0].path == 'main.py'
    assert provider.provide('main','g').records[0].assignment_evidence[-1]['source']=='VALUE = 9'


def test_relative_src_package_init(tmp_path):
    provider = project(tmp_path, {'src/pkg/__init__.py':'from .rules import *\ndef f(): return VALUE\n',
                                  'src/pkg/rules.py':'VALUE = 7\n'})
    result = provider.provide('pkg','f')
    assert result.records[0].path == 'src/pkg/rules.py'
    assert not result.missing


@pytest.mark.parametrize('defs', ["__all__ = make_exports()\nVALUE=1\n", "__all__=['VALUE']\n__all__.append('OTHER')\nVALUE=1\n"])
def test_dynamic_exports_report_missing_without_execution(tmp_path, defs):
    provider = project(tmp_path, {'defs.py':defs, 'main.py':'from defs import *\ndef f(): return VALUE\n'})
    result = provider.provide('main','f')
    assert not result.records
    assert any(r['symbol']=='VALUE' and 'Dynamic' in r['reason'] or 'dynamic' in r['reason'] for r in result.missing)


def test_reexports_and_cycles_report_missing(tmp_path):
    provider = project(tmp_path, {'a.py':'from b import VALUE\n', 'b.py':'VALUE=1\n',
                                  'main.py':'from a import *\ndef f(): return VALUE\n'})
    result = provider.provide('main','f')
    assert not result.records and result.missing[0]['symbol']=='VALUE'
    (tmp_path/'a.py').write_text('from b import *\n')
    (tmp_path/'b.py').write_text('from a import *\n')
    result = provider.provide('main','f')
    assert not result.records and any('cycle' in r['reason'] for r in result.missing)


def test_source_side_effects_never_execute_and_symlink_escape_is_rejected(tmp_path):
    marker = tmp_path/'executed'
    provider = project(tmp_path, {'defs.py':f'raise RuntimeError("never import")\nopen({str(marker)!r}, "w").write("bad")\nVALUE=1\n',
                                  'main.py':'from defs import *\ndef f(): return VALUE\n'})
    assert provider.provide('main','f').records[0].symbol=='VALUE'
    assert not marker.exists()
    (tmp_path/'escaped.py').symlink_to('/etc/passwd')
    with pytest.raises(ValueError,match='escapes'):
        provider.lookup('escaped','VALUE')


def test_assignment_forward_cycle_is_explicitly_unresolved_and_bounded(tmp_path):
    provider = project(tmp_path, {'defs.py':'A = B\nB = A\n'})
    record = provider.lookup('defs','B')
    assert len(record.assignment_evidence)==2
    assert record.assignment_unresolved == ['B']
    (tmp_path/'defs.py').write_text('A0 = 1\n'+''.join(f'A{i} = A{i-1}+1\n' for i in range(1,50)))
    record = provider.lookup('defs','A49')
    assert len(record.assignment_evidence)<=32
    assert 'assignment evidence limit reached' in record.assignment_unresolved


def test_last_local_binding_wins_over_earlier_definition(tmp_path):
    provider = project(tmp_path, {'main.py':'def VALUE(): return 1\nVALUE = 2\ndef f(): return VALUE\n'})
    record = provider.provide('main','f').records[0]
    assert record.assignment_evidence[-1]['source'] == 'VALUE = 2'
    assert not record.returns


def test_nested_assignment_does_not_shadow_outer_global_reference(tmp_path):
    provider = project(tmp_path, {'main.py':'VALUE = 1\ndef f():\n    def helper():\n        VALUE = 2\n        return VALUE\n    return VALUE\n'})
    assert provider.provide('main','f').records[0].symbol == 'VALUE'


def test_annotation_reference_resolves_before_parameter_shadow(tmp_path):
    provider = project(tmp_path, {'main.py':'VALUE = int\ndef f(VALUE: VALUE): return VALUE\n'})
    assert provider.provide('main','f').records[0].symbol == 'VALUE'


def test_mutated_all_and_deleted_module_binding_are_unresolved(tmp_path):
    provider = project(tmp_path, {'defs.py':"A=1\nB=2\n__all__=['A']\n__all__[0]='B'\n",
        'main.py':'from defs import *\ndef f(): return A,B\n'})
    bundle = provider.provide('main','f')
    assert not bundle.records and {r['symbol'] for r in bundle.missing} == {'A','B'}
    (tmp_path/'main.py').write_text('VALUE=1\ndel VALUE\ndef f(): return VALUE\n')
    bundle = provider.provide('main','f')
    assert not bundle.records and bundle.missing[0]['symbol']=='VALUE'


def test_conditional_prerequisite_and_builtin_shadow_not_fabricated(tmp_path):
    provider = project(tmp_path, {'defs.py':'A=1\nif flag:\n    A=2\nB=A\n'})
    record = provider.lookup('defs','B')
    assert record.assignment_unresolved == ['A']
    assert all(row['source'] != 'A=1' for row in record.assignment_evidence)
    (tmp_path/'defs.py').write_text('list=custom_factory\nB=list([1])\n')
    record = provider.lookup('defs','B')
    assert 'custom_factory' in record.assignment_unresolved
    assert any(row['source']=='list=custom_factory' for row in record.assignment_evidence)


def test_function_local_import_is_reported_not_wrong_global_lookup(tmp_path):
    provider = project(tmp_path, {'a.py':'VALUE=1\n','b.py':'VALUE=2\n',
        'main.py':'from a import VALUE\ndef f():\n    from b import VALUE\n    return VALUE\n'})
    bundle=provider.provide('main','f')
    assert not bundle.records
    assert bundle.missing[0]['symbol']=='VALUE'


@pytest.mark.parametrize('mutation', ['A.append(7)', "A['x']=7"])
def test_mutation_does_not_present_stale_direct_binding(tmp_path, mutation):
    provider=project(tmp_path, {'main.py':f'A={{}}\n{mutation}\ndef f(): return A\n'})
    bundle=provider.provide('main','f')
    assert not bundle.records and bundle.missing[0]['symbol']=='A'


def test_receiver_mutation_prerequisite_is_explicitly_unresolved(tmp_path):
    provider=project(tmp_path, {'defs.py':'A=[]\nA.append(7)\nB=A\n'})
    record=provider.lookup('defs','B')
    assert record.assignment_unresolved == ['A']
    assert all(row['source']!='A=[]' for row in record.assignment_evidence)


def test_demand_lookup_rejects_stale_mutated_or_deleted_value(tmp_path):
    provider=project(tmp_path, {'main.py':'A=[]\nA.append(7)\n'})
    with pytest.raises(LookupError, match='mutated'):
        provider.lookup('main','A')
    (tmp_path/'main.py').write_text('A=1\ndel A\n')
    with pytest.raises(LookupError, match='deleted'):
        provider.lookup('main','A')


def test_dynamic_module_namespace_is_missing_without_running_exec(tmp_path):
    provider=project(tmp_path, {'defs.py':'VALUE=1\nexec("VALUE=2")\n',
                               'main.py':'from defs import *\ndef f(): return VALUE\n'})
    bundle=provider.provide('main','f')
    assert not bundle.records and any('Dynamic module namespace' in item['reason'] for item in bundle.missing)
