"""Fail-closed candidate execution using Bubblewrap and SlipCover."""
from __future__ import annotations

import ast
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import Any

from adaptive_testgen.schema import Coverage, ExecutionResult, Target

_EXCLUDED = {".git", ".env", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "artifacts", "node_modules"}


def _relative(name: str) -> str:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts or "\\" in name:
        raise ValueError(f"Expected safe project-relative path: {name!r}")
    return str(path)


def _hashes(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and not p.is_symlink()}


def _copy_project(source: Path, destination: Path) -> None:
    def ignore(directory: str, names: list[str]) -> set[str]:
        rejected: set[str] = set()
        for name in names:
            path = Path(directory) / name
            if name in _EXCLUDED or name.startswith(".") or name.endswith((".pem", ".key", ".p12")):
                rejected.add(name)
            elif path.is_symlink():
                raise ValueError(f"Project symlink rejected: {path.relative_to(source)}")
        return rejected
    shutil.copytree(source, destination, ignore=ignore)


def _coverage(raw: dict[str, Any], source: str, targets: list[str]) -> Coverage:
    result = Coverage()
    found: set[str] = set()
    for name, data in raw.get("files", {}).items():
        path = Path(name)
        if path.is_absolute():
            try:
                relative = path.relative_to(source).as_posix()
            except ValueError:
                continue
        else:
            relative = path.as_posix()
        if relative not in targets:
            continue
        found.add(relative)
        for key, covered in (("executed_lines", True), ("missing_lines", False)):
            for line in data.get(key, []):
                target = Target(relative, line)
                result.universe.add(target)
                if covered:
                    result.covered.add(target)
        for key, covered in (("executed_branches", True), ("missing_branches", False)):
            for start, end in data.get(key, []):
                target = Target(relative, start, end)
                result.universe.add(target)
                if covered:
                    result.covered.add(target)
    if found != set(targets):
        raise ValueError(f"SlipCover omitted target files: {sorted(set(targets) - found)}")
    return result


class Runner:
    """Execute pytest suites against immutable copied source.

    ``bubblewrap`` is the production backend. ``trusted-process`` is explicitly
    unsafe and exists only for hand-authored offline fixtures on restricted CI.
    No automatic fallback occurs when sandbox creation is unavailable.
    """

    def __init__(self, project_root: Path, python: str, timeout: float = 30.0,
                 *, backend: str = "bubblewrap", output_limit: int = 16000,
                 memory_limit: int = 2 * 1024**3, file_limit: int = 16 * 1024**2) -> None:
        self.project_root = Path(project_root).resolve()
        self.python = str(Path(python).resolve())
        self.timeout = timeout
        self.backend = backend
        self.output_limit = output_limit
        self.memory_limit = memory_limit
        self.file_limit = file_limit
        if backend not in {"bubblewrap", "trusted-process"}:
            raise ValueError("backend must be bubblewrap or trusted-process")
        if not self.project_root.is_dir() or not Path(self.python).is_file():
            raise ValueError("Project root and Python interpreter must exist")
        if timeout <= 0 or output_limit <= 0 or memory_limit <= 0 or file_limit <= 0:
            raise ValueError("Resource limits must be positive")

    def probe(self, target_files: list[str]) -> Coverage:
        """Measure the static SlipCover universe without importing target modules."""
        result = self.run({}, target_files)
        if result.outcome != "no_tests":
            raise RuntimeError(f"Coverage probe failed: {result.outcome}: {result.stderr} {result.details}")
        return Coverage(result.coverage.universe, set())

    def stable_suite(self, tests: dict[str, str], target_files: list[str], repeats: int = 2) -> ExecutionResult:
        """Replay the complete proposed suite in fresh processes; retain only stable success."""
        if repeats < 2:
            raise ValueError("Stable-suite replay requires at least two repetitions")
        results = [self.run(tests, target_files) for _ in range(repeats)]
        first = results[0]
        same = all(r.outcome == first.outcome and r.coverage.to_dict() == first.coverage.to_dict()
                   and (r.collected, r.passed, r.failed, r.skipped) ==
                   (first.collected, first.passed, first.failed, first.skipped) for r in results)
        first.details["replay"] = [{"outcome": r.outcome, "duration": r.duration,
                                   "coverage": r.coverage.to_dict()} for r in results]
        first.duration = sum(r.duration for r in results)
        if not same:
            first.outcome = "unstable"
            first.coverage.covered.clear()
        return first

    def run(self, tests: dict[str, str], target_files: list[str]) -> ExecutionResult:
        started = time.monotonic()
        targets = [_relative(name) for name in target_files]
        if not targets:
            raise ValueError("At least one target file is required")
        for name in targets:
            file = self.project_root / name
            if not file.is_file() or file.suffix != ".py" or file.is_symlink():
                raise ValueError(f"Target is not an original Python file: {name}")
        for name, code in tests.items():
            normalized = _relative(name)
            if not normalized.endswith(".py") or Path(normalized).name == "conftest.py":
                raise ValueError("Candidate files must be Python test modules, not conftest.py")
            try:
                ast.parse(code, filename=name)
            except SyntaxError as exc:
                return ExecutionResult("syntax", duration=time.monotonic() - started, stderr=str(exc))
        with tempfile.TemporaryDirectory(prefix="adaptive-exec-") as temporary:
            root = Path(temporary)
            project, test_dir, harness, output = (root / name for name in ("project", "tests", "harness", "output"))
            for directory in (test_dir, harness, output):
                directory.mkdir()
            try:
                _copy_project(self.project_root, project)
            except (ValueError, OSError) as exc:
                return ExecutionResult("infrastructure", stderr=str(exc), details={"backend": self.backend})
            before = _hashes(project)
            for name in targets:
                if name not in before:
                    return ExecutionResult("infrastructure", stderr=f"Target excluded from sandbox: {name}")
            originals = {name: sha256((self.project_root / name).read_bytes()).hexdigest() for name in before}
            for name, code in tests.items():
                path = test_dir / _relative(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(code)
            shutil.copyfile(Path(__file__).with_name("_worker.py"), harness / "_worker.py")
            (harness / "pytest.ini").write_text("[pytest]\n")
            if self.backend == "bubblewrap":
                project_view, tests_view, harness_view, output_view = "/project", "/tests", "/harness", "/out"
            else:
                project_view, tests_view, harness_view, output_view = map(str, (project, test_dir, harness, output))
            command = [self.python, "-m", "slipcover", "--branch", "--source", project_view,
                       "--json", "--out", f"{output_view}/coverage.json", f"{harness_view}/_worker.py",
                       project_view, tests_view, f"{output_view}/report.json", f"{harness_view}/pytest.ini",
                       json.dumps(targets)]
            environment = {"PATH": f"{Path(self.python).parent}:/usr/bin:/bin", "HOME": "/tmp",
                           "LANG": "C.UTF-8", "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1",
                           "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "TMPDIR": "/tmp"}
            if self.backend == "bubblewrap":
                bwrap = shutil.which("bwrap")
                if not bwrap:
                    return ExecutionResult("infrastructure", stderr="Bubblewrap executable unavailable")
                prefix = [bwrap, "--unshare-all", "--die-with-parent", "--new-session", "--cap-drop", "ALL"]
                for mount_path in ("/usr", "/lib", "/lib64", str(Path(self.python).parent.parent)):
                    if Path(mount_path).exists():
                        prefix += ["--ro-bind", mount_path, mount_path]
                prefix += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
                           "--ro-bind", str(project), project_view, "--ro-bind", str(test_dir), tests_view,
                           "--ro-bind", str(harness), harness_view, "--bind", str(output), output_view,
                           "--chdir", project_view, "--", *command]
                command = prefix
            config = root / "launcher.json"
            config.write_text(json.dumps({"command": command, "memory_limit": self.memory_limit,
                                          "file_limit": self.file_limit}))
            launcher = [self.python, str(Path(__file__).with_name("_isolate.py")), str(config)]
            timed_out = False
            with (output / "stdout.txt").open("wb") as stdout, (output / "stderr.txt").open("wb") as stderr:
                try:
                    process = subprocess.Popen(launcher, cwd=project, env=environment, stdout=stdout,
                                               stderr=stderr, start_new_session=True)
                    try:
                        process.wait(timeout=self.timeout)
                    except subprocess.TimeoutExpired:
                        timed_out = True
                    finally:
                        # Also clean orphaned descendants after a normal root-process exit.
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        process.wait()
                except OSError as exc:
                    return ExecutionResult("infrastructure", stderr=str(exc), details={"backend": self.backend})
            result = ExecutionResult("infrastructure", duration=time.monotonic() - started,
                                     returncode=process.returncode, details={"backend": self.backend,
                                     "isolated": self.backend == "bubblewrap", "source_hashes": before})
            for name in ("stdout", "stderr"):
                with (output / f"{name}.txt").open("rb") as stream:
                    value = stream.read(self.output_limit + 1)
                setattr(result, name, value[:self.output_limit].decode(errors="replace"))
                result.details[f"{name}_truncated"] = len(value) > self.output_limit
            after = _hashes(project)
            originals_after = {name: sha256((self.project_root / name).read_bytes()).hexdigest()
                               if (self.project_root / name).is_file() else "missing" for name in before}
            result.details["source_unchanged"] = before == after and before == originals and originals == originals_after
            if not result.details["source_unchanged"]:
                result.stderr += "\nOriginal-source integrity check failed"
                return result
            if timed_out:
                result.outcome = "timeout"
                return result
            try:
                report = json.loads((output / "report.json").read_text())
                raw_coverage = json.loads((output / "coverage.json").read_text())
                measured = _coverage(raw_coverage, project_view, targets)
                canonical = _coverage(json.loads((output / "universe.json").read_text()), project_view, targets)
                if canonical.covered:
                    raise ValueError("Static universe unexpectedly contains execution hits")
                result.details["raw_coverage"] = measured.to_dict()
                unexpected = measured.universe - canonical.universe
                if unexpected:
                    result.details["unexpected_runtime_targets"] = Coverage(unexpected).to_dict()["universe"]
                    raise ValueError("Runtime coverage exceeds original-source canonical universe")
                result.details["coverage_universe_policy"] = "original_source_compile_dont_inherit_v2"
                result.details["measurement_schema"] = "canonical-source-v2"
                result.details["canonical_source_hashes"] = {name: before[name] for name in targets}
                result.details["canonical_universe_sha256"] = sha256(
                    json.dumps(Coverage(canonical.universe).to_dict(), sort_keys=True).encode()
                ).hexdigest()
                result.details["canonical_targets_absent_from_raw"] = Coverage(
                    canonical.universe - measured.universe).to_dict()["universe"]
                result.coverage = Coverage(canonical.universe, measured.covered)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                result.stderr += f"\nMissing/invalid execution report: {exc}"
                return result
            for key in ("collected", "passed", "failed", "skipped"):
                setattr(result, key, int(report[key]))
            errors = report["errors"]
            result.details["test_report"] = report.get("test_report")
            if errors:
                result.outcome = next((kind for kind in ("syntax", "import", "collection", "assertion", "runtime")
                                       if kind in errors), "runtime")
            elif result.skipped:
                result.outcome = "skipped"
            elif result.collected == 0 or process.returncode == 5:
                result.outcome = "no_tests"
            elif process.returncode == 0 and result.passed == result.collected:
                result.outcome = "passed"
            if result.outcome != "passed":
                result.coverage.covered.clear()
            return result
