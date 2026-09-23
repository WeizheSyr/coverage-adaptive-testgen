"""Real SlipCover/pytest integration; Bubblewrap is required, never silently skipped."""
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from adaptive_testgen.execution import Runner
from adaptive_testgen.schema import Target


@pytest.fixture
def runner(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "subject.py").write_text(
        "def choose(x):\n"
        "    if x > 0:\n"
        "        return 'yes'\n"
        "    return 'no'\n"
        "\n"
        "class Box:\n"
        "    async def value(self):\n"
        "        return 7\n"
    )
    return Runner(project, sys.executable, timeout=15)


def test_real_branch_universe_and_original_coordinates(runner):
    universe = runner.probe(["subject.py"])
    assert not universe.covered
    assert {t for t in universe.universe if t.kind == "branch"} == {
        Target("subject.py", 2, 3), Target("subject.py", 2, 4)
    }
    result = runner.run({"test_one.py": "from subject import choose\ndef test_yes():\n    assert choose(1) == 'yes'\n"}, ["subject.py"])
    assert result.outcome == "passed", result.to_dict()
    assert result.coverage.universe == universe.universe
    assert Target("subject.py", 2, 3) in result.coverage.covered
    assert Target("subject.py", 2, 4) not in result.coverage.covered
    assert result.details["source_unchanged"]


@pytest.mark.parametrize(("code", "outcome"), [
    ("def test_broken(: pass", "syntax"),
    ("import no_such_candidate_dependency\ndef test_x(): pass", "import"),
    ("raise ValueError('collection boom')", "collection"),
    ("raise ValueError('ImportError: misleading text')", "collection"),
    ("def test_x(): raise ValueError('runtime boom')", "runtime"),
    ("from subject import choose\ndef test_x():\n    choose(-1)\n    assert False", "assertion"),
    ("x = 1", "no_tests"),
    ("import pytest\n@pytest.mark.skip\ndef test_x(): pass", "skipped"),
    ("import pytest\n@pytest.mark.xfail\ndef test_x(): assert False", "skipped"),
    ("import pytest\n@pytest.mark.xfail\ndef test_x(): pass", "skipped"),
    ("import pytest\n@pytest.mark.xfail(strict=True)\ndef test_x(): pass", "skipped"),
])
def test_failure_classification_never_accepts_coverage(runner, code, outcome):
    result = runner.run({"test_one.py": code}, ["subject.py"])
    assert result.outcome == outcome, result.to_dict()
    assert not result.coverage.covered


def test_async_class_original_source_and_stability(runner):
    suite = {"test_async.py": "import asyncio\nfrom subject import Box\ndef test_async():\n    assert asyncio.run(Box().value()) == 7\n"}
    result = runner.stable_suite(suite, ["subject.py"])
    assert result.outcome == "passed", result.to_dict()
    assert len(result.details["replay"]) == 2
    assert Target("subject.py", 8) in result.coverage.covered


def test_timeout_and_descendant_cleanup(runner, tmp_path):
    marker = tmp_path / "escaped.txt"
    runner.timeout = 1
    unique = f"adaptive-descendant-{uuid4().hex}"
    child = f"import time;time.sleep(30);open({str(marker)!r},'w').write({unique!r})"
    code = (
        "import subprocess, sys, time\n"
        "def test_timeout():\n"
        f"    subprocess.Popen([sys.executable, '-c', {child!r}])\n"
        "    time.sleep(30)\n"
    )
    result = runner.run({"test_timeout.py": code}, ["subject.py"])
    assert result.outcome == "timeout", result.to_dict()
    assert not result.coverage.covered
    assert not marker.exists()
    for process in Path("/proc").iterdir():
        if process.name.isdigit():
            try:
                command = (process / "cmdline").read_bytes()
            except (FileNotFoundError, PermissionError, ProcessLookupError):
                continue
            assert unique.encode() not in command, f"Leaked descendant: {process.name}"


def test_filesystem_env_network_boundaries(runner, tmp_path, monkeypatch):
    secret = tmp_path / "credential.txt"
    secret.write_text("canary-secret")
    monkeypatch.setenv("OPENAI_API_KEY", "canary-secret")
    (runner.project_root / ".env").write_text("SECRET=canary-secret")
    code = (
        "import os, socket, pathlib, pytest\n"
        "def test_isolation():\n"
        "    assert 'OPENAI_API_KEY' not in os.environ\n"
        f"    with pytest.raises(OSError): pathlib.Path({str(secret)!r}).read_text()\n"
        "    assert not pathlib.Path('/project/.env').exists()\n"
        "    with pytest.raises(OSError): pathlib.Path('/project/subject.py').write_text('corrupted')\n"
        "    with pytest.raises(OSError):\n"
        "        socket.create_connection(('198.51.100.1', 443), timeout=.2)\n"
    )
    result = runner.run({"test_security.py": code}, ["subject.py"])
    assert result.outcome == "passed", result.to_dict()
    assert "canary-secret" not in result.stdout + result.stderr


def test_symlink_and_traversal_rejected(runner, tmp_path):
    with pytest.raises(ValueError):
        runner.run({"../test_escape.py": "pass"}, ["subject.py"])
    (runner.project_root / "escape.py").symlink_to(tmp_path / "outside.py")
    result = runner.run({}, ["subject.py"])
    assert result.outcome == "infrastructure"
    assert "symlink" in result.stderr


def test_failed_suite_raw_coverage_is_diagnostic_only(runner):
    result = runner.stable_suite({"test_one.py": "from subject import choose\ndef test_bad():\n    choose(1)\n    assert False\n"}, ["subject.py"])
    assert result.outcome == "assertion"
    assert not result.coverage.covered
    assert result.details["raw_coverage"]["covered"]


def test_output_is_bounded(runner):
    result = runner.run({"test_print.py": "def test_x():\n    print('X' * 30000)\n    assert False\n"}, ["subject.py"])
    assert len(result.stdout) <= runner.output_limit
    assert result.details["stdout_truncated"]


def test_zero_branch_denominator_is_none(runner):
    (runner.project_root / "plain.py").write_text("def answer():\n    return 42\n")
    result = runner.run({"test_plain.py": "from plain import answer\ndef test_answer(): assert answer() == 42\n"}, ["plain.py"])
    assert result.outcome == "passed", result.to_dict()
    assert result.coverage.rates() == {"line": 1.0, "branch": None}


def test_missing_isolation_never_falls_back(runner, monkeypatch):
    monkeypatch.setattr("adaptive_testgen.execution.runner.shutil.which", lambda _: None)
    result = runner.run({}, ["subject.py"])
    assert result.outcome == "infrastructure"
    assert "Bubblewrap" in result.stderr
    assert not result.coverage.covered


@pytest.mark.parametrize("future", [False, True])
def test_multiline_annotation_universe_is_fixed_before_import_and_execution(runner, future):
    prefix = "from __future__ import annotations\n" if future else ""
    source = prefix + (
        "from typing import Generator\n"
        "def values(\n"
        "        value: int,\n"
        ") -> Generator[int, None, None]:\n"
        "    if value:\n"
        "        yield value\n"
        "    else:\n"
        "        yield 0\n"
    )
    (runner.project_root / "annotated.py").write_text(source)
    targets = ["annotated.py"]
    initial = runner.probe(targets)
    untouched = runner.run({"test_noimport.py": "def test_noimport(): assert True\n"}, targets)
    imported = runner.run({"test_import.py": "import annotated\ndef test_import(): assert callable(annotated.values)\n"}, targets)
    called = runner.stable_suite({"test_call.py": "from annotated import values\ndef test_call():\n    assert list(values(2)) == [2]\n    assert list(values(0)) == [0]\n"}, targets)
    for result in (untouched, imported, called):
        assert result.outcome == "passed", result.to_dict()
        assert result.coverage.universe == initial.universe
        assert result.details["measurement_schema"] == "canonical-source-v2"
    assert not untouched.coverage.covered
    assert imported.coverage.covered < called.coverage.covered
    assert called.coverage.covered <= initial.universe
    assert (runner.project_root / "annotated.py").read_text() == source
    if not future:
        annotation = Target("annotated.py", 4)
        assert annotation in initial.universe
        assert annotation in imported.coverage.covered
        assert annotation in {Target(**t) for t in untouched.details["canonical_targets_absent_from_raw"]}


def test_probe_compiles_without_evaluating_annotations_or_importing_source(runner):
    source = "raise RuntimeError('must not import to probe')\ndef f(\n    x: missing_annotation,\n) -> int:\n    return x\n"
    (runner.project_root / "dangerous.py").write_text(source)
    initial = runner.probe(["dangerous.py"])
    assert initial.universe and not initial.covered
    result = runner.run({"test_import.py": "import dangerous\ndef test_x(): pass\n"}, ["dangerous.py"])
    assert result.outcome == "collection"
    assert result.coverage.universe == initial.universe
    assert not result.coverage.covered


def test_canonical_universe_respects_slipcover_project_exclusions(runner):
    (runner.project_root / "pyproject.toml").write_text('[tool.slipcover]\nexclude-also = ["CUSTOM_IGNORE"]\n')
    (runner.project_root / "excluded.py").write_text("def f():\n    return 1  # CUSTOM_IGNORE\n")
    initial = runner.probe(["excluded.py"])
    result = runner.run({"test_excluded.py": "from excluded import f\ndef test_x(): assert f() == 1\n"}, ["excluded.py"])
    assert result.outcome == "passed", result.to_dict()
    assert result.coverage.universe == initial.universe
    assert Target("excluded.py", 2) not in initial.universe
