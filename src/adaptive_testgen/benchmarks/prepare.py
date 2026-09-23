"""Verify upstream CSVs, fetch pinned project trees, and freeze resolved targets.

Run via ``python -m adaptive_testgen.benchmarks.prepare --help``. Downloads
are preparation only: no benchmark dependencies are installed or code executed.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import json
import time
import tokenize
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

COMMIT = "17a4c2a2ecb40b60e32a7e4a437db03573612f11"
REPO = "https://github.com/plasma-umass/codamosa"
CSV_HASHES = {
    "cm_modules.csv": "24daeab09177ec3f279add4740844b6ed0c464cc499e863de7ca7f71d0fc085a",
    "1_0_modules.csv": "5ef054e366bf8fb5ca03eb4f0d9101cbb89914c958f8d970c8546b4bc9623658",
}
STRATA = {"version": 1, "complex_if": "decision_complexity >= 10 or source_span_lines >= 50"}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_blob_hash(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def load_targets(manifests: Path) -> list[dict[str, str]]:
    """Check pinned bytes before accepting any target IDs."""
    targets = []
    seen: set[tuple[str, str]] = set()
    for filename, expected in CSV_HASHES.items():
        raw = (manifests / filename).read_bytes()
        if digest(raw) != expected:
            raise ValueError(f"Manifest checksum mismatch: {filename}")
        for root, module in csv.reader(io.StringIO(raw.decode())):
            parts = Path(root).parts
            if len(parts) < 2 or parts[0] != "test-apps" or ".." in parts:
                raise ValueError(f"Unsafe project path: {root}")
            if not all(p.isidentifier() for p in module.split(".")):
                raise ValueError(f"Invalid module: {module}")
            key = root, module
            if key in seen:
                raise ValueError(f"Duplicate benchmark target: {key}")
            seen.add(key)
            targets.append({"suite": "CM" if filename.startswith("cm") else "PY",
                            "project": parts[1], "source_root": "/".join(parts[2:]),
                            "module": module})
    return targets


def _safe_child(root: Path, relative: str) -> Path:
    path = root / relative
    if Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise ValueError(f"Unsafe artifact path: {relative}")
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Artifact escapes root: {relative}")
    return path


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "adaptive-testgen-benchmark-preparer"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 3:
                raise
            time.sleep(2 ** attempt)
        except (TimeoutError, urllib.error.URLError):
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("Unreachable download retry state")


def download_project(project: str, metadata: dict[str, Any], destination: Path, *,
                     source_only: bool = False, workers: int = 12) -> None:
    """Download a project subtree, verifying every Git blob and tree identity.

    Existing files are verified and reused; mismatches are errors, never overwritten.
    Symlinks/submodules are excluded explicitly to prevent host traversal.
    """
    entry = metadata["projects"][project]
    tree_sha = entry["tree_sha"]
    root = destination / project
    if (root / ".adaptive-source-receipt.json").exists():
        verify_project(root, tree_sha)
        return
    tree = json.loads(_get(f"https://api.github.com/repos/plasma-umass/codamosa/git/trees/{tree_sha}?recursive=1"))
    if tree.get("sha") != tree_sha or tree.get("truncated"):
        raise ValueError("Incomplete or wrong project tree response")
    root = destination / project
    root.mkdir(parents=True, exist_ok=True)
    excluded = []
    selected = []
    excluded_dirs = {"test", "tests", "testing", "doc", "docs", "documentation", "examples",
                     ".github", ".azure-pipelines", "changelogs", "benchmarks"}
    for item in tree["tree"]:
        if item["type"] == "tree":
            continue
        relative = item["path"]
        _safe_child(root, relative)
        reason = None
        if item["type"] != "blob" or item["mode"] == "120000":
            reason = "symlink_or_submodule"
        elif source_only and Path(relative).parts[0].lower() in excluded_dirs:
            reason = "source_only_excludes_upstream_tests_docs_examples"
        if reason:
            excluded.append({"path": relative, "reason": reason, "git_sha": item["sha"]})
        else:
            selected.append(item)

    def fetch(item: dict[str, Any]) -> dict[str, str]:
        relative = item["path"]
        target = _safe_child(root, relative)
        url = f"https://raw.githubusercontent.com/plasma-umass/codamosa/{COMMIT}/{entry['path']}/{urllib.parse.quote(relative)}"
        data = target.read_bytes() if target.exists() else _get(url)
        if git_blob_hash(data) != item["sha"]:
            raise ValueError(f"Git blob mismatch: {target}")
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                out.write(data)
            target.chmod(0o755 if item["mode"] == "100755" else 0o644)
        return {"path": relative, "git_sha": item["sha"], "sha256": digest(data)}

    with ThreadPoolExecutor(max_workers=workers) as executor:
        records = list(executor.map(fetch, selected))
    receipt = {"repository": REPO, "commit": COMMIT, "project": project,
               "tree_sha": tree_sha, "files": records, "excluded": excluded}
    receipt_path = root / ".adaptive-source-receipt.json"
    text = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    if receipt_path.exists() and receipt_path.read_text() != text:
        raise ValueError("Existing source receipt differs")
    if not receipt_path.exists():
        receipt_path.write_text(text)


def verify_project(root: Path, expected_tree: str) -> dict[str, Any]:
    receipt = json.loads((root / ".adaptive-source-receipt.json").read_text())
    if receipt["commit"] != COMMIT or receipt["tree_sha"] != expected_tree:
        raise ValueError("Wrong project provenance")
    for record in receipt["files"]:
        raw = _safe_child(root, record["path"]).read_bytes()
        if digest(raw) != record["sha256"] or git_blob_hash(raw) != record["git_sha"]:
            raise ValueError(f"Modified benchmark source: {record['path']}")
    return receipt


def resolve_module(root: Path, source_root: str, module: str) -> Path:
    base = _safe_child(root, source_root) / Path(*module.split("."))
    possibilities = [base.with_suffix(".py"), base / "__init__.py"]
    found = [p for p in possibilities if p.is_file()]
    if len(found) != 1:
        raise ValueError(f"Module resolution found {len(found)} files: {module}")
    return found[0]


class _Complexity(ast.NodeVisitor):
    """Documented syntax proxy, not a claim of exact CFG cyclomatic complexity."""
    def __init__(self) -> None:
        self.score = 1

    def generic_visit(self, node: ast.AST) -> None:
        if isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp, ast.ExceptHandler)):
            self.score += 1
        elif isinstance(node, ast.BoolOp):
            self.score += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            self.score += 1 + len(node.ifs)
        elif isinstance(node, ast.Match):
            self.score += max(0, len(node.cases) - 1)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            return  # nested scopes have their own complexity
        super().generic_visit(node)


def method_records(path: Path) -> list[dict[str, Any]]:
    with tokenize.open(path) as stream:
        tree = ast.parse(stream.read())
    records: list[dict[str, Any]] = []

    def visit(node: ast.AST, prefix: str = "") -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = f"{prefix}.{child.name}" if prefix else child.name
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    counter = _Complexity()
                    for statement in child.body:
                        counter.visit(statement)
                    start = min([child.lineno, *(d.lineno for d in child.decorator_list)])
                    end = child.end_lineno or child.lineno
                    span = end - start + 1
                    records.append({"qualname": name, "start_line": start, "end_line": end,
                                    "source_span_lines": span, "decision_complexity": counter.score,
                                    "stratum": "complex" if counter.score >= 10 or span >= 50 else "ordinary",
                                    "async": isinstance(child, ast.AsyncFunctionDef)})
                visit(child, name)
            else:
                visit(child, prefix)
    visit(tree)
    return records


def environment_plan(project: str, root: Path, source_root: str = "") -> dict[str, Any]:
    requirements = root / source_root / "package2.txt"
    if not requirements.exists():
        requirements = root / source_root / "package.txt"
    return {"name": "cat-bench-" + project.lower().replace("_", "-"),
            "python": "3.11", "status": "prepared_not_installed",
            "channels": ["conda-forge"],
            "upstream_requirements": str(requirements.relative_to(root)) if requirements.exists() else None,
            "requirements_sha256": digest(requirements.read_bytes()) if requirements.exists() else None,
            "compatibility_deviations": [
                "Python 3.11 selected for shared harness; historical Docker Python/environment equivalence unverified.",
                "Do not silently drop incompatible upstream pins; record each replacement and validate imports.",
                "Install shared runner separately or reconcile pytest/SlipCover pins with an explicit deviation record."],
            "commands": [["conda", "create", "-n", "cat-bench-" + project.lower().replace("_", "-"),
                          "-c", "conda-forge", "python=3.11", "pip"],
                         ["conda", "run", "-n", "cat-bench-" + project.lower().replace("_", "-"),
                          "python", "-m", "pip", "install", "-r", str(requirements.resolve())]],
            "required_gates": ["dependency solve", "module import smoke in sandbox", "coverage denominator check",
                               "conda explicit export", "pip freeze", "clean environment reconstruction"]}


def freeze(manifests: Path, sources: Path, output: Path) -> dict[str, Any]:
    metadata = json.loads((manifests / "projects.json").read_text())
    if metadata["commit"] != COMMIT or metadata["repository"] != REPO:
        raise ValueError("Unrecognized project metadata")
    targets = load_targets(manifests)
    checked: dict[str, dict[str, Any]] = {}
    records = []
    for target in targets:
        project = target["project"]
        root = sources / project
        record: dict[str, Any] = dict(target)
        record["target_id"] = f"{target['suite']}:{project}:{target['module']}"
        if not root.exists():
            record.update(status="unprepared", reason="project_not_downloaded")
        else:
            if project not in checked:
                entry = metadata["projects"][project]
                receipt = verify_project(root, entry["tree_sha"])
                checked[project] = {"tree_sha": entry["tree_sha"], "environment": environment_plan(project, root, target["source_root"]),
                                    "excluded_files": receipt["excluded"]}
            try:
                path = resolve_module(root, target["source_root"], target["module"])
                record.update(status="source_ready_environment_unverified", file=str(path.relative_to(root)),
                              source_sha256=digest(path.read_bytes()), methods=method_records(path))
            except (ValueError, SyntaxError, UnicodeError) as exc:
                record.update(status="excluded", reason=f"{type(exc).__name__}: {exc}")
        records.append(record)
    result = {"schema_version": 1, "repository": REPO, "commit": COMMIT, "strata": STRATA,
              "manifest_checksums": CSV_HASHES, "projects_metadata_sha256": digest((manifests / "projects.json").read_bytes()),
              "projects": checked, "targets": records,
              "ready_for_experiment": False,
              "remaining_gate": "project environments, imports, and coverage denominators require validation"}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifests", type=Path, default=Path("benchmarks/manifests"))
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--download", nargs="*", default=[], help="Project names or all; no dependency installation")
    parser.add_argument("--source-only", action="store_true", help="Explicitly exclude upstream test/doc/example directories")
    parser.add_argument("--output", type=Path, required=True, help="New immutable JSON path; must not exist")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; choose a new versioned manifest path")
    metadata = json.loads((args.manifests / "projects.json").read_text())
    targets = load_targets(args.manifests)
    projects = sorted({t["project"] for t in targets}) if args.download == ["all"] else args.download
    for project in projects:
        print(f"Preparing {project}", flush=True)
        download_project(project, metadata, args.sources, source_only=args.source_only)
        print(f"Verified {project}", flush=True)
    freeze(args.manifests, args.sources, args.output)


if __name__ == "__main__":
    main()
