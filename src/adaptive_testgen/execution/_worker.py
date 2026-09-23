"""Pytest reporting plugin executed inside the restricted child, under SlipCover."""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path
from typing import Any, TypedDict

import pytest
from slipcover import Slipcover
from slipcover.branch import preinstrument
from slipcover.config import read_config


class ReportData(TypedDict):
    collected: int
    passed: int
    failed: int
    skipped: int
    errors: list[str]
    test_report: dict


class Reporter:
    def __init__(self) -> None:
        self.data: ReportData = {"collected": 0, "passed": 0, "failed": 0, "skipped": 0, "errors": [],
                                 "test_report": {"version": 1, "collection_complete": False,
                                                 "collection_issues": [], "items": [], "phases": []}}
        self.skipped: set[str] = set()
        self.failed: set[str] = set()

    def pytest_collection_finish(self, session) -> None:
        self.data["collected"] = len(session.items)
        self.data["test_report"]["collection_complete"] = True
        self.data["test_report"]["items"] = [
            {"nodeid": item.nodeid, "originalname": getattr(item, "originalname", None),
             "definition_lineno": item.location[1] + 1 if item.location[1] is not None else None}
            for item in session.items]

    def pytest_collectreport(self, report) -> None:
        if report.failed or report.skipped:
            self.data["test_report"]["collection_issues"].append(
                {"nodeid": report.nodeid, "outcome": report.outcome})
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
        self.data["test_report"]["phases"].append({
            "nodeid": report.nodeid, "when": report.when, "outcome": report.outcome,
            "xfail": hasattr(report, "wasxfail") or str(report.longrepr).startswith("[XPASS(strict)]"),
        })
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


def main() -> None:
    project, tests, report_path, config_path, target_json = sys.argv[1:]
    # Compile only: imports/annotations/user code must not execute to define the
    # denominator. dont_inherit prevents this harness's future annotations flag
    # from leaking into SUT code; source-declared future flags still take effect.
    # The CLI exports exclusion patterns only for its -m pytest path, whereas
    # this harness is a script. Resolve the same already-validated project config.
    coverage_config = read_config()
    static = Slipcover(branch=True, exclude_lines=coverage_config.get("exclude-lines"),
                       exclude_also=coverage_config.get("exclude-also"))
    for relative in json.loads(target_json):
        filename = str(Path(project) / relative)
        tree = preinstrument(ast.parse(Path(filename).read_bytes(), filename=filename))
        compiled = compile(tree, filename, "exec", dont_inherit=True)
        static.code_lines[filename] = set(Slipcover.lines_from_code(compiled))
        static.code_branches[filename] = set(Slipcover.branches_from_code(compiled))
    Path(report_path).with_name("universe.json").write_text(json.dumps(static.get_coverage()))
    sys.path[:0] = [project, str(Path(project) / "src")]
    reporter = Reporter()
    code = pytest.main([
        "-q", "--tb=short", "--disable-warnings", "-p", "no:cacheprovider",
        "-c", config_path, "--confcutdir", tests, tests,
    ], plugins=[reporter])
    # Count execution-valid test cases, not successful call phases whose
    # fixtures may subsequently fail during teardown.
    phases_by_node: dict[str, list[dict[str, Any]]] = {}
    for phase in reporter.data["test_report"]["phases"]:
        phases_by_node.setdefault(phase["nodeid"], []).append(phase)
    reporter.data["passed"] = sum(
        len(phases) == 3
        and {p["when"] for p in phases} == {"setup", "call", "teardown"}
        and all(p["outcome"] == "passed" and not p["xfail"] for p in phases)
        for phases in phases_by_node.values()
    )
    reporter.data["test_report"]["passed_count_policy"] = "all_three_phases_passed_no_xfail"
    reporter.data["skipped"] = len(reporter.skipped)
    reporter.data["failed"] = len(reporter.failed)
    Path(report_path).write_text(json.dumps(reporter.data))
    raise SystemExit(int(code))


if __name__ == "__main__":
    main()
