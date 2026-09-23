"""Command construction only; callers own isolated execution and cost accounting."""
from __future__ import annotations

from pathlib import Path
from typing import Any

HISTORICAL_COVERUP_COMMIT = "130238ebedff38c7671a4a7d47fbea942f13b527"
LOCAL_REVIEWED_COVERUP_COMMIT = "d9ca25b9282621d2779560f2be397ab0683a6733"


def coverup_command(python: Path, source: Path, tests: Path, output: Path,
                    model: str = "gpt-4o-2024-05-13", *, concurrency: int | None = None) -> list[str]:
    """One historical-protocol pass; three accumulation passes are NOT repeats.

    No dollar-budget flag exists. External process deadline and API accounting are
    required. Backend/model compatibility must be probed before paid use.
    """
    command = [str(python), "-m", "coverup", "--source-dir", str(source),
               "--tests-dir", str(tests), "--save-coverage-to", str(output / "coverage"),
               "--model", model, "--max-attempts", "3", "--isolate-tests",
               "--prompt-family", "gpt-v2", "--repeat-tests", "5",
               "--install-missing-modules", "--write-requirements-to", str(output / "missing-modules.txt"),
               "--pytest-args", "--rootdir . -c /dev/null",
               "--log-file", str(output / "coverup.log"), "--checkpoint", str(output / "checkpoint.json")]
    if concurrency is not None:
        if concurrency < 1:
            raise ValueError("Concurrency must be positive")
        command.extend(["--max-concurrency", str(concurrency)])
    return command


def pynguin_command(python: Path, project: Path, module: str, output: Path,
                    seconds: int, seed: int) -> list[str]:
    if seconds < 1 or not all(p.isidentifier() for p in module.split(".")):
        raise ValueError("Invalid module or time budget")
    return [str(python), "-m", "pynguin", "--project-path", str(project),
            "--module-name", module, "--output-path", str(output), "--algorithm", "DYNAMOSA",
            "--maximum-search-time", str(seconds), "--seed", str(seed)]


def diagnose_pynguin(returncode: int | None, stdout: str, stderr: str, *,
                     timed_out: bool = False, generated_tests: int = 0) -> dict[str, Any]:
    """Preserve raw outcome; text hint is evidence, not a fabricated success metric."""
    log = stdout + "\n" + stderr
    if timed_out:
        category = "timeout"
    elif returncode is None:
        category = "not_started"
    elif returncode < 0:
        category = "signal"
    else:
        category = {0: "completed", 1: "setup_failed", 2: "no_tests_generated",
                    3: "final_metrics_failed"}.get(returncode, "tool_error")
    return {"category": category, "returncode": returncode, "generated_test_files": generated_tests,
            "import_failure_hint": "ModuleNotFoundError" in log or "ImportError" in log,
            "validated_by_shared_runner": False,
            "coverage": None, "coverage_na_reason": "requires_shared_runner_remeasurement"}
