"""Offline contracts for the source-only evidence builder; no subprocess/SUT tests."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location('preflight_formal_script', Path(__file__).parents[1] / 'scripts/preflight-formal.py')
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_fixture_checks_actual_source_path_hash_and_deferred_dependencies():
    text = module.import_fixture('thonny.jedi_utils', Path('/project/a"b.py'), 'abc', deferred=True)
    compile(text, '<fixture>', 'exec')
    assert 'mod.__file__' in text and 'sha256(actual.read_bytes())' in text
    assert 'import jedi.parser_utils' in text and 'import parso.python.tree' in text
    assert 'selected.parse_source' in text


def test_evidence_writer_refuses_overwrite(tmp_path):
    target = tmp_path / 'proof.json'
    module.write_new(target, {'passed': False})
    with pytest.raises(FileExistsError):
        module.write_new(target, {'passed': True})
    assert json.loads(target.read_text()) == {'passed': False}


def test_dirty_runtime_refused_before_manifest_or_execution(tmp_path, monkeypatch):
    runtime = tmp_path / 'frozen'
    runtime.mkdir()
    receipt = tmp_path / 'runtime.json'
    receipt.write_text(json.dumps({'commit': 'abc', 'dirty': False, 'source_files': {}}))
    engine = SimpleNamespace(__file__=str(runtime / 'src/adaptive_testgen/generation/engine.py'),
                             code_provenance=lambda: {'commit': 'abc', 'dirty': True, 'source_files': {}})
    monkeypatch.setattr(module.sys, 'path', list(module.sys.path))
    monkeypatch.setattr(module.importlib, 'import_module', lambda name: engine)
    monkeypatch.setattr(module.sys, 'argv', ['preflight-formal.py', '--runtime', str(runtime),
                        '--runtime-receipt', str(receipt), '--manifest', str(tmp_path / 'not-read.json'),
                        '--output', str(tmp_path / 'out')])
    with pytest.raises(ValueError, match='clean commit'):
        module.main()
    assert not (tmp_path / 'out').exists()
