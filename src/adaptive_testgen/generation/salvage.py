"""Conservative, source-preserving test selection; never execution or admission.

The caller must execute the subset and replay the whole accepted suite afresh.
Failed-run coverage is never used. Unsupported structures yield an explicit refusal.
"""
from __future__ import annotations

import ast
from collections import Counter
from hashlib import sha256
from pathlib import PurePosixPath
from typing import Any

from adaptive_testgen.schema import ExecutionResult


def salvage_candidate(code: str, execution: ExecutionResult, candidate_filename: str) -> dict[str, Any]:
    """Keep only fully passed top-level functions, dropping whole parameter groups."""
    evidence: dict[str, Any] = {"policy": "top_level_all_phases_v1",
                                "original_sha256": sha256(code.encode()).hexdigest(),
                                "candidate_filename": candidate_filename}

    def reject(reason: str) -> dict[str, Any]:
        return {"eligible": False, "reason": reason, "code": None,
                "included": [], "excluded": [], "evidence": evidence}

    if execution.outcome not in {"assertion", "runtime", "skipped", "import"}:
        return reject("unsupported execution outcome")
    if execution.returncode not in {0, 1}:
        return reject("pytest did not complete normally")
    report = execution.details.get("test_report")
    if not isinstance(report, dict) or report.get("version") != 1:
        return reject("missing structured test report")
    if report.get("collection_complete") is not True or report.get("collection_issues") != []:
        return reject("incomplete or unsuccessful collection")
    items, phases = report.get("items"), report.get("phases")
    if not isinstance(items, list) or not items or not isinstance(phases, list):
        return reject("malformed structured test report")
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return reject("unparseable candidate")
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
    names = [n.name for n in functions]
    if not names or len(set(names)) != len(names):
        return reject("missing or duplicate top-level tests")
    # Test classes, async tests, conditional definitions and dynamically produced
    # test functions are deliberately outside this first policy.
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and (node.name.startswith("Test") or any(
                isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")
                for n in node.body)):
            return reject("test classes unsupported")
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            if node not in functions:
                return reject("non-top-level or async tests unsupported")
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)) and node.id in names:
            return reject("test rebinding unsupported")
        if isinstance(node, (ast.ImportFrom, ast.Import)) and any((a.asname or a.name) in names for a in node.names):
            return reject("test rebinding unsupported")
    by_name = {n.name: n for n in functions}
    mapped: dict[str, str] = {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("nodeid"), str):
            return reject("malformed collected item")
        nodeid = item["nodeid"]
        parts = nodeid.split("::")
        if len(parts) != 2 or PurePosixPath(parts[0]).name != candidate_filename or nodeid in mapped:
            return reject("unsupported or duplicate collected item")
        name = parts[1].split("[", 1)[0]
        if name not in by_name or item.get("originalname") != name:
            return reject("collected item does not match source function")
        node = by_name[name]
        start = min([node.lineno, *[d.lineno for d in node.decorator_list]])
        if type(item.get("definition_lineno")) is not int or item["definition_lineno"] not in {start, node.lineno}:
            return reject("collected definition does not match source coordinates")
        mapped[nodeid] = name
    if set(mapped.values()) != set(names) or len(items) != execution.collected:
        return reject("source and collection inventories differ")
    by_node: dict[str, list[dict[str, Any]]] = {nodeid: [] for nodeid in mapped}
    for phase in phases:
        if not isinstance(phase, dict) or not isinstance(phase.get("nodeid"), str):
            return reject("malformed test phase")
        if (phase["nodeid"] not in by_node or not isinstance(phase.get("when"), str)
                or phase["when"] not in {"setup", "call", "teardown"}):
            return reject("unknown test phase or nodeid")
        if (not isinstance(phase.get("outcome"), str) or phase["outcome"] not in {"passed", "failed", "skipped"}
                or type(phase.get("xfail")) is not bool):
            return reject("malformed test outcome")
        by_node[phase["nodeid"]].append(phase)
    passing: dict[str, bool] = {}
    for nodeid, reports in by_node.items():
        counts = Counter(r["when"] for r in reports)
        # A failed/skipped setup legitimately has no call, but every completed
        # item must still report setup and teardown exactly once.
        if counts["setup"] != 1 or counts["teardown"] != 1 or counts["call"] > 1:
            return reject("incomplete or duplicate phase reports")
        if counts["call"] == 0 and any(r["when"] == "setup" and r["outcome"] == "passed" for r in reports):
            return reject("missing call after passed setup")
        passing[nodeid] = counts["call"] == 1 and all(r["outcome"] == "passed" and not r["xfail"] for r in reports)
    included = [name for name in names if all(passing[n] for n in mapped if mapped[n] == name)]
    excluded = [name for name in names if name not in included]
    evidence.update(node_outcomes=passing, included_count=len(included), excluded_count=len(excluded))
    if not included or not excluded:
        return reject("requires both passed and excluded test functions")
    remove: set[int] = set()
    for name in excluded:
        node = by_name[name]
        start = min([node.lineno, *[d.lineno for d in node.decorator_list]])
        assert node.end_lineno is not None
        remove.update(range(start - 1, node.end_lineno))
    selected = "".join(line for number, line in enumerate(code.splitlines(keepends=True)) if number not in remove)
    try:
        ast.parse(selected)
    except (SyntaxError, ValueError):
        return reject("subset is not valid Python")
    evidence.update(selected_sha256=sha256(selected.encode()).hexdigest(), removed_lines=sorted(n + 1 for n in remove))
    return {"eligible": True, "reason": "fully passed top-level tests selected; fresh replay required",
            "code": selected, "included": included, "excluded": excluded, "evidence": evidence}
