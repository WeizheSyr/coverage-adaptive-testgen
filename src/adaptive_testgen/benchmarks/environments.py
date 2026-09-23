"""Static compatibility survey and explicit, audited per-project Conda builder.

Survey never executes source or claims imports succeed. Installation is opt-in
for one named project, with an explicit versioned requirements file.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tokenize
from pathlib import Path
from typing import Any

from .prepare import digest


def survey(manifest: dict[str, Any], sources: Path) -> dict[str, Any]:
    projects = []
    for project in sorted({target["project"] for target in manifest["targets"]}):
        root = sources / project
        targets = [target for target in manifest["targets"] if target["project"] == project]
        source_roots = {target["source_root"] for target in targets}
        if len(source_roots) != 1:
            raise ValueError(f"Multiple source roots require explicit environment plans: {project}")
        requirements_root = root / next(iter(source_roots))
        req = requirements_root / "package2.txt"
        if not req.exists():
            req = requirements_root / "package.txt"
        pins: dict[str, str] = {}
        if req.exists():
            for line in req.read_text().splitlines():
                if "==" in line and not line.startswith("#"):
                    package, version = line.split("==", 1)
                    pins[package.lower().replace("_", "-")] = version
        imported: set[str] = set()
        hazards = []
        for target in targets:
            if not target.get("file"):
                continue
            path = root / target["file"]
            try:
                with tokenize.open(path) as stream:
                    source = stream.read()
                tree = ast.parse(source)
            except (SyntaxError, UnicodeError) as exc:
                hazards.append({"module": target["module"], "kind": "parse_failure", "detail": str(exc)})
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(alias.name.split(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    imported.add(node.module.split(".")[0])
                    if node.module == "collections":
                        names = sorted(alias.name for alias in node.names if alias.name in {
                            "Mapping", "MutableMapping", "Sequence", "MutableSequence", "Iterable",
                            "Callable", "Set", "MutableSet", "Iterator", "Container"})
                        if names:
                            hazards.append({"module": target["module"], "kind": "legacy_collections_abc_import",
                                            "line": node.lineno, "names": names,
                                            "caveat": "static occurrence; may be protected by compatibility fallback"})
                    if node.module.startswith("distutils"):
                        hazards.append({"module": target["module"], "kind": "distutils_dependency",
                                        "line": node.lineno, "caveat": "Python 3.12 removes stdlib distutils; Python 3.11 chosen"})
        local = {target["module"].split(".")[0] for target in targets}
        imported -= local | sys.stdlib_module_names | {"__future__"}
        conflicts = []
        for package, current in [("pytest", "8.4.2"), ("slipcover", "1.1.0")]:
            if package in pins and pins[package] != current:
                conflicts.append({"package": package, "upstream": pins[package], "shared_harness": current})
        python_spec_lines = []
        for name in ("setup.py", "setup.cfg", "pyproject.toml", "tox.ini"):
            if (root / name).exists():
                for index, line in enumerate((root / name).read_text(errors="replace").splitlines(), 1):
                    if re.search(r"python_requires|requires-python|python =|envlist", line):
                        python_spec_lines.append({"file": name, "line": index, "text": line.strip()})
        projects.append({"project": project, "benchmark_modules": len(targets),
                         "source_status_counts": {status: sum(t["status"] == status for t in targets)
                                                  for status in sorted({t["status"] for t in targets})},
                         "upstream_requirements": str(req) if req.exists() else None,
                         "requirements_sha256": digest(req.read_bytes()) if req.exists() else None,
                         "pinned_packages": pins, "harness_pin_conflicts": conflicts,
                         "external_import_candidates": sorted(imported), "static_hazards": hazards,
                         "python_spec_evidence": python_spec_lines,
                         "environment_status": "not_validated_by_this_survey",
                         "required_actions": ["curate runtime dependencies with explicit historical deviations",
                                              "create independent Conda environment", "sandbox all target imports",
                                              "validate coverage denominators", "export and reconstruct locks"]})
    return {"schema_version": 1, "kind": "static_environment_feasibility",
            "source_commit": manifest["commit"], "projects": projects,
            "caveat": "Import candidates are module names, not verified PyPI package mappings; static hazards are not observed failures."}


def build_project(project: str, name: str, requirements: Path, output: Path, *,
                  python: str = "3.11") -> None:
    """Opt-in dependency preparation. Does not execute benchmark/generated tests."""
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
        raise ValueError("Unsafe Conda environment name")
    if output.exists():
        raise FileExistsError("Use a new build evidence directory")
    existing = json.loads(subprocess.check_output(["conda", "env", "list", "--json"], text=True))
    if any(Path(prefix).name == name for prefix in existing["envs"]):
        raise ValueError("Conda environment exists; choose a new name to preserve it")
    output.mkdir(parents=True)
    raw = requirements.read_bytes()
    (output / "requirements-input.txt").write_bytes(raw)
    commands = [["conda", "create", "-n", name, f"python={python}", "pip", "-y"],
                ["conda", "run", "-n", name, "python", "-m", "pip", "install", "-r", str(requirements.resolve())],
                ["conda", "run", "-n", name, "python", "-m", "pip", "check"]]
    # Dependency tooling gets ordinary OS settings, never inherited model credentials.
    environment = {key: value for key, value in os.environ.items()
                   if key in {"PATH", "HOME", "LANG", "LC_ALL", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"}}
    results = []
    for index, command in enumerate(commands):
        try:
            result = subprocess.run(command, capture_output=True, text=True, env=environment, timeout=1800)
            returncode, stdout, stderr = result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired as exc:
            returncode, stdout, stderr = 124, str(exc.stdout or ""), str(exc.stderr or "")
        (output / f"step-{index}.stdout").write_text(stdout)
        (output / f"step-{index}.stderr").write_text(stderr)
        results.append({"command": command, "returncode": returncode})
        if returncode:
            break
    success = all(step["returncode"] == 0 for step in results) and len(results) == len(commands)
    if success:
        for filename, command in [
            ("conda-linux-64-explicit.txt", ["conda", "list", "-n", name, "--explicit"]),
            ("pip-freeze.txt", ["conda", "run", "-n", name, "python", "-m", "pip", "freeze", "--all"]),
        ]:
            (output / filename).write_text(subprocess.check_output(command, text=True, env=environment))
        packages = json.loads(subprocess.check_output(["conda", "list", "-n", name, "--json"], text=True, env=environment))
        (output / "pip-requirements.txt").write_text("".join(
            f"{package['name']}=={package['version']}\n" for package in packages if package["channel"] == "pypi"))
    record = {"project": project, "environment": name, "requirements_sha256": digest(raw),
              "steps": results, "dependency_install_passed": success,
              "benchmark_ready": False, "remaining_gates": ["sandbox imports", "coverage denominators", "clean reconstruction"]}
    (output / "build-result.json").write_text(json.dumps(record, indent=2) + "\n")
    if not success:
        raise RuntimeError(f"Dependency preparation failed; see {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--install-project")
    parser.add_argument("--environment")
    parser.add_argument("--requirements", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    if args.install_project:
        if args.install_project not in {target["project"] for target in manifest["targets"]}:
            parser.error("Project is not in the pinned suite")
        if not args.environment or not args.requirements:
            parser.error("Installation requires explicit --environment and --requirements")
        build_project(args.install_project, args.environment, args.requirements, args.output)
    else:
        result = survey(manifest, args.sources)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    main()
