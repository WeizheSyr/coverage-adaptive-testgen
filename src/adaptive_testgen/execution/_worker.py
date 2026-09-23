"""Pytest reporting plugin executed inside the restricted child, under SlipCover."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import TypedDict

import pytest


class ReportData(TypedDict):
    collected: int
    passed: int
    failed: int
    skipped: int
    errors: list[str]


class Reporter:
    def __init__(self) -> None:
        self.data: ReportData = {"collected": 0, "passed": 0, "failed": 0, "skipped": 0, "errors": []}
        self.skipped: set[str] = set()
        self.failed: set[str] = set()

    def pytest_collection_finish(self, session) -> None:
        self.data["collected"] = len(session.items)

    def pytest_collectreport(self, report) -> None:
        if report.failed:
            crash = getattr(report.longrepr, "reprcrash", None)
            message = str(getattr(crash, "message", report.longrepr)).strip()
            kind = "collection"
            if re.match(r"(?:E\s+)?(?:SyntaxError|IndentationError)(?::|\s)", message):
                kind = "syntax"
            elif re.match(r"(?:E\s+)?(?:ImportError|ModuleNotFoundError)(?::|\s)", message):
                kind = "import"
            self.data["errors"].append(kind)
        if report.skipped:
            self.skipped.add(report.nodeid)

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(self, item, call):
        result = yield
        report = result.get_result()
        if report.skipped or hasattr(report, "wasxfail") or str(report.longrepr).startswith("[XPASS(strict)]"):
            self.skipped.add(report.nodeid)
        elif report.failed:
            self.failed.add(report.nodeid)
            value = call.excinfo.value if call.excinfo else None
            if isinstance(value, (ImportError, ModuleNotFoundError)):
                kind = "import"
            elif isinstance(value, AssertionError) or type(value).__name__ == "Failed":
                kind = "assertion"
            else:
                kind = "runtime"
            self.data["errors"].append(kind)
        elif report.when == "call" and report.passed:
            self.data["passed"] += 1


def main() -> None:
    project, tests, report_path, config_path = sys.argv[1:]
    sys.path[:0] = [project, str(Path(project) / "src")]
    reporter = Reporter()
    code = pytest.main([
        "-q", "--tb=short", "--disable-warnings", "-p", "no:cacheprovider",
        "-c", config_path, "--confcutdir", tests, tests,
    ], plugins=[reporter])
    reporter.data["skipped"] = len(reporter.skipped)
    reporter.data["failed"] = len(reporter.failed)
    Path(report_path).write_text(json.dumps(reporter.data))
    raise SystemExit(int(code))


if __name__ == "__main__":
    main()
