"""Offline external generator execution; shared-runner measurement remains separate."""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any

from adaptive_testgen.benchmarks.baselines import diagnose_pynguin, pynguin_command
from adaptive_testgen.execution.runner import Runner, _copy_project, _hashes, _relative
from adaptive_testgen.schema import ExecutionResult

PYNGUIN_VERSION = "0.47.0"


@dataclass
class ExternalResult:
    diagnosis: dict[str, Any]
    tests: dict[str, str] = field(default_factory=dict)
    validation: ExecutionResult | None = None
    duration: float = 0.0
    stdout: str = ""
    stderr: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "diagnosis": self.diagnosis, "tests": self.tests,
            "validation": self.validation.to_dict() if self.validation else None,
            "duration": self.duration, "stdout": self.stdout, "stderr": self.stderr,
            "details": self.details,
        }


class PynguinRunner:
    """Run pinned DYNAMOSA with no host network or credentials, then replay its output.

    ``wall_seconds`` limits the generation plus shared evaluation attempt. Search time
    is Pynguin's own inner budget and must leave room for startup/export/evaluation.
    The caller may disable immediate remeasurement and call ``remeasure`` explicitly.
    """

    def __init__(self, project_root: Path, python: str, *, validation_python: str | None = None,
                 output_limit: int = 16000, memory_limit: int = 2 * 1024**3) -> None:
        self.project_root = Path(project_root).resolve()
        self.python = str(Path(python).resolve())
        self.validation_python = validation_python or self.python
        self.output_limit = output_limit
        self.memory_limit = memory_limit
        if not self.project_root.is_dir() or output_limit < 1 or memory_limit < 1:
            raise ValueError("Invalid project or resource limits")

    def remeasure(self, tests: dict[str, str], target_files: list[str], *,
                  timeout: float = 30, repeats: int = 2) -> ExecutionResult:
        """Use the shared original-source evaluator, never Pynguin's private coverage."""
        return Runner(self.project_root, self.validation_python, timeout).stable_suite(
            tests, target_files, repeats
        )

    def run(self, module: str, target_files: list[str], *, search_seconds: int = 5,
            wall_seconds: float = 30, seed: int = 1, remeasure: bool = True) -> ExternalResult:
        started = time.monotonic()
        if wall_seconds <= 0:
            raise ValueError("Wall budget must be positive")
        targets = [_relative(name) for name in target_files]
        if not targets or any(not (self.project_root / name).is_file() for name in targets):
            raise ValueError("Original target files must exist")
        # Validate arguments through the shared official command adapter even if setup fails.
        command = pynguin_command(Path(self.python), Path("/project"), module,
                                   Path("/generated"), search_seconds, seed)
        result = ExternalResult(diagnose_pynguin(None, "", ""))
        result.details = {"tool": "pynguin", "required_version": PYNGUIN_VERSION,
                          "command": command, "seed": seed, "search_seconds": search_seconds,
                          "wall_seconds_limit": wall_seconds, "token_budget": None,
                          "backend": "bubblewrap", "network": "private_namespace",
                          "validation_python": self.validation_python,
                          "validation_environment": "explicit_shared_evaluator" if self.validation_python != self.python else "standalone_pynguin_environment"}

        def finish(category: str | None = None) -> ExternalResult:
            if category:
                result.diagnosis["category"] = category
            result.duration = time.monotonic() - started
            return result

        environment = {"PATH": f"{Path(self.python).parent}:/usr/bin:/bin", "HOME": "/tmp",
                       "LANG": "C.UTF-8", "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1",
                       "PYNGUIN_DANGER_AWARE": "1", "TMPDIR": "/tmp", "OPENBLAS_NUM_THREADS": "1"}
        bwrap = shutil.which("bwrap")
        if not bwrap or not Path(self.python).is_file():
            result.stderr = "Missing Bubblewrap or dedicated Pynguin interpreter"
            return finish("setup_failed")
        try:
            metadata = subprocess.run(
                [self.python, "-c", "import importlib.metadata as m,json,sys;print(json.dumps({'version':m.version('pynguin'),'python':sys.version,'requires_python':m.metadata('pynguin')['Requires-Python']}))"],
                env=environment, capture_output=True, text=True, timeout=wall_seconds, check=True,
            )
            result.details["environment"] = json.loads(metadata.stdout)
            if result.details["environment"]["version"] != PYNGUIN_VERSION:
                raise ValueError("Installed Pynguin version differs from pinned release")
        except subprocess.TimeoutExpired:
            return finish("timeout")
        except (OSError, subprocess.CalledProcessError, ValueError) as exc:
            result.stderr = f"Pynguin setup verification failed: {exc}"
            return finish("setup_failed")
        with tempfile.TemporaryDirectory(prefix="adaptive-pynguin-") as temporary:
            scratch = Path(temporary)
            source, generated, logs = (scratch / name for name in ("source", "generated", "logs"))
            generated.mkdir()
            logs.mkdir()
            try:
                _copy_project(self.project_root, source)
            except (OSError, ValueError) as exc:
                result.stderr = str(exc)
                return finish("setup_failed")
            before = _hashes(source)
            result.details["source_hashes"] = before
            if not set(targets) <= before.keys():
                result.stderr = "A target was excluded from the source sandbox"
                return finish("setup_failed")
            environment["PYTHONPATH"] = "/project:/project/src"
            prefix = [bwrap, "--unshare-all", "--die-with-parent", "--new-session", "--cap-drop", "ALL"]
            for mount in ("/usr", "/lib", "/lib64", str(Path(self.python).parent.parent)):
                if Path(mount).exists():
                    prefix += ["--ro-bind", mount, mount]
            prefix += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
                       "--ro-bind", str(source), "/project", "--bind", str(generated), "/generated",
                       "--chdir", "/generated", "--", *command]
            launcher_config = scratch / "launcher.json"
            launcher_config.write_text(json.dumps({"command": prefix, "memory_limit": self.memory_limit,
                                                   "file_limit": 16 * 1024**2}))
            launcher = [sys.executable, str(Path(__file__).with_name("_isolate.py")), str(launcher_config)]
            timed_out = False
            with (logs / "stdout").open("wb") as stdout, (logs / "stderr").open("wb") as stderr:
                try:
                    process = subprocess.Popen(launcher, cwd=generated, env=environment, stdout=stdout,
                                               stderr=stderr, start_new_session=True)
                    try:
                        process.wait(timeout=max(.001, wall_seconds - (time.monotonic() - started)))
                    except subprocess.TimeoutExpired:
                        timed_out = True
                    finally:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        process.wait()
                except OSError as exc:
                    result.stderr = str(exc)
                    return finish("setup_failed")
            for name in ("stdout", "stderr"):
                with (logs / name).open("rb") as stream:
                    raw = stream.read(self.output_limit + 1)
                setattr(result, name, raw[:self.output_limit].decode(errors="replace"))
                result.details[f"{name}_truncated"] = len(raw) > self.output_limit
            after = _hashes(source)
            original_after = {name: sha256((self.project_root / name).read_bytes()).hexdigest()
                              if (self.project_root / name).is_file() else "missing" for name in before}
            result.details["source_unchanged"] = before == after == original_after
            if not result.details["source_unchanged"]:
                result.stderr += "\nOriginal source integrity check failed"
                return finish("setup_failed")
            for path in sorted(generated.rglob("*")):
                if path.is_symlink():
                    result.stderr += "\nGenerated symlinks are not valid output"
                    return finish("setup_failed")
                if path.is_file() and path.name.startswith("test_") and path.suffix == ".py":
                    result.tests[path.relative_to(generated).as_posix()] = path.read_text()
            result.diagnosis = diagnose_pynguin(process.returncode, result.stdout, result.stderr,
                                               timed_out=timed_out, generated_tests=len(result.tests))
            result.details["generation_seconds"] = time.monotonic() - started
            if result.diagnosis["category"] == "completed" and not result.tests:
                result.diagnosis["category"] = "no_tests_generated"
        if timed_out:
            return finish()
        if remeasure and result.tests:
            remaining = wall_seconds - (time.monotonic() - started)
            if remaining <= 0:
                return finish("timeout")
            result.validation = self.remeasure(result.tests, targets, timeout=remaining / 2, repeats=2)
            result.diagnosis["validated_by_shared_runner"] = True
            result.diagnosis["validation_outcome"] = result.validation.outcome
            if result.validation.outcome == "passed":
                result.diagnosis["coverage"] = result.validation.coverage.to_dict()
                result.diagnosis["coverage_na_reason"] = None
            else:
                result.diagnosis["coverage_na_reason"] = f"shared_runner_{result.validation.outcome}"
            if result.validation.outcome == "timeout" or time.monotonic() - started > wall_seconds:
                result.validation.coverage.covered.clear()
                result.diagnosis["coverage"] = None
                result.diagnosis["coverage_na_reason"] = "end_to_end_wall_timeout"
                return finish("timeout")
        return finish()
