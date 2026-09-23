"""Optional real Pynguin integration: all candidates still use Bubblewrap."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from adaptive_testgen.execution.external import PynguinRunner


@pytest.fixture
def pynguin_python():
    configured = os.environ.get("PYNGUIN_PYTHON")
    python = Path(configured) if configured else Path(sys.prefix).parent / "adaptive-pynguin/bin/python"
    try:
        available = python.is_file()
    except OSError:
        available = False
    if not available:
        if configured:
            pytest.fail("Explicit PYNGUIN_PYTHON is unavailable")
        pytest.skip("Optional Pynguin Conda environment has not been provisioned")
    return str(python)


@pytest.mark.parametrize("configured", [False, True])
@pytest.mark.parametrize("denied", [False, True])
def test_pynguin_environment_unavailable(monkeypatch, configured, denied):
    candidate = Path("/unavailable-pynguin/bin/python")
    if configured:
        monkeypatch.setenv("PYNGUIN_PYTHON", str(candidate))
    else:
        monkeypatch.delenv("PYNGUIN_PYTHON", raising=False)
        candidate = Path(sys.prefix).parent / "adaptive-pynguin/bin/python"
    original = Path.is_file

    def is_file(path):
        if path == candidate:
            if denied:
                raise PermissionError("inaccessible optional environment")
            return False
        return original(path)

    monkeypatch.setattr(Path, "is_file", is_file)
    expected = pytest.fail.Exception if configured else pytest.skip.Exception
    with pytest.raises(expected):
        pynguin_python.__wrapped__()


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    (root / "subject.py").write_text("def choose() -> int:\n    return 42\n")
    return root


def test_real_pynguin_generated_tests_remeasured(project, pynguin_python):
    result = PynguinRunner(project, pynguin_python, validation_python=sys.executable).run("subject", ["subject.py"], search_seconds=1, wall_seconds=30, seed=42)
    assert result.diagnosis["category"] == "completed", result.to_dict()
    assert result.tests
    assert result.validation is not None and result.validation.outcome == "passed", result.tests
    assert result.validation.coverage.rates() == {"line": 1.0, "branch": None}
    assert result.details["source_unchanged"]
    assert result.details["environment"]["version"] == "0.47.0"
    assert result.diagnosis["validated_by_shared_runner"]


def test_missing_dependency_is_setup_failure(project, pynguin_python):
    (project / "subject.py").write_text("import missing_baseline_package_12345\ndef f(x:int): return x\n")
    result = PynguinRunner(project, pynguin_python, validation_python=sys.executable).run("subject", ["subject.py"], search_seconds=1)
    assert result.diagnosis["category"] == "setup_failed", result.to_dict()
    assert result.validation is None and not result.tests


def test_no_callable_module_is_explicit_not_success(project, pynguin_python):
    (project / "subject.py").write_text("CONSTANT = 1\n")
    result = PynguinRunner(project, pynguin_python, validation_python=sys.executable).run("subject", ["subject.py"], search_seconds=1)
    assert result.diagnosis["category"] in {"no_tests_generated", "setup_failed"}, result.to_dict()
    assert result.validation is None and not result.tests
    assert result.diagnosis["coverage"] is None


def test_import_timeout_is_external_deadline(project, pynguin_python):
    (project / "subject.py").write_text("import time\ntime.sleep(30)\ndef f(x:int): return x\n")
    result = PynguinRunner(project, pynguin_python, validation_python=sys.executable).run("subject", ["subject.py"], search_seconds=1, wall_seconds=1)
    assert result.diagnosis["category"] == "timeout", result.to_dict()
    assert result.duration < 5
    assert result.validation is None


def test_generator_secrets_filesystem_network_are_isolated(project, pynguin_python, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "external-canary-secret")
    secret = tmp_path / "credential.txt"
    secret.write_text("external-canary-secret")
    (project / ".env").write_text("TOKEN=external-canary-secret")
    checks = (
        "import os, socket\nfrom pathlib import Path\n"
        "assert 'OPENAI_API_KEY' not in os.environ\n"
        "assert not Path('/project/.env').exists()\n"
        f"assert not Path({str(secret)!r}).exists()\n"
        "try:\n    Path('/project/subject.py').write_text('corrupt')\n"
        "except OSError:\n    pass\nelse:\n    raise AssertionError('writable source')\n"
        "try:\n    socket.create_connection(('198.51.100.1', 443), timeout=.1)\n"
        "except OSError:\n    pass\nelse:\n    raise AssertionError('host network')\n"
        "def value() -> int:\n    return 7\n"
    )
    (project / "subject.py").write_text(checks)
    result = PynguinRunner(project, pynguin_python, validation_python=sys.executable).run("subject", ["subject.py"], search_seconds=1, remeasure=False)
    assert result.diagnosis["category"] == "completed", result.to_dict()
    assert result.tests and result.details["source_unchanged"]
    assert not result.diagnosis["validated_by_shared_runner"]
    assert "external-canary-secret" not in result.stdout + result.stderr


def test_external_missing_sandbox_never_falls_back(project, monkeypatch):
    monkeypatch.setattr("adaptive_testgen.execution.external.shutil.which", lambda _: None)
    result = PynguinRunner(project, sys.executable).run("subject", ["subject.py"])
    assert result.diagnosis["category"] == "setup_failed"
    assert not result.tests and result.validation is None


def test_external_missing_interpreter_is_setup_failure(project):
    result = PynguinRunner(project, "/not/a/python").run("subject", ["subject.py"])
    assert result.diagnosis["category"] == "setup_failed"
    assert not result.tests


def test_generated_xfail_is_preserved_and_rejected(project, pynguin_python):
    (project / "subject.py").write_text("def crash() -> int:\n    return 1 // 0\n")
    result = PynguinRunner(project, pynguin_python, validation_python=sys.executable).run(
        "subject", ["subject.py"], search_seconds=1, seed=42
    )
    assert result.diagnosis["category"] == "completed", result.to_dict()
    assert result.validation is not None and result.validation.outcome == "skipped", result.to_dict()
    assert any("xfail" in text for text in result.tests.values())
    assert not result.validation.coverage.covered
    assert result.diagnosis["coverage"] is None


def test_src_layout_shared_coordinates(project, pynguin_python):
    source = project / "src" / "tiny_package"
    source.mkdir(parents=True)
    (source / "__init__.py").write_text("")
    (source / "subject.py").write_text("def value() -> int:\n    return 7\n")
    result = PynguinRunner(project, pynguin_python, validation_python=sys.executable).run(
        "tiny_package.subject", ["src/tiny_package/subject.py"], search_seconds=1
    )
    assert result.diagnosis["category"] == "completed", result.to_dict()
    assert result.validation is not None and result.validation.outcome == "passed", result.to_dict()
    assert {target.path for target in result.validation.coverage.universe} == {"src/tiny_package/subject.py"}
