"""Reconstruct each frozen SUT environment and repeat sandboxed module probes."""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import subprocess
from pathlib import Path

from build_all_environments import CLEAN_ENV, ROOT, probe_module, run_command


def rebuild(project: str, source: Path, manifest: dict, output: Path) -> dict:
    destination = output / project
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "rebuild-result.json"
    if result_path.exists():
        return json.loads(result_path.read_text())
    name = "adaptive-rebuild-" + project.lower().replace("_", "-") + "-v1"
    existing = json.loads(subprocess.check_output(["conda", "env", "list", "--json"], env=CLEAN_ENV))
    if any(Path(p).name == name for p in existing["envs"]):
        raise RuntimeError(f"Refusing existing rebuild environment {name}")
    commands = [["conda", "create", "-n", name, "--file", str(source / "conda-linux-64-explicit.txt"), "-y", "-q"],
                ["conda", "run", "-n", name, "python", "-m", "pip", "install", "-r", str(source / "pip-requirements.txt")],
                ["conda", "run", "-n", name, "python", "-m", "pip", "check"]]
    steps = []
    for i, command in enumerate(commands):
        code = run_command(command, destination / f"step-{i}")
        steps.append({"command": command, "returncode": code})
        if code:
            break
    ready = len(steps) == len(commands) and all(s["returncode"] == 0 for s in steps)
    modules = []
    distributions_equal = False
    if ready:
        actual = json.loads(subprocess.check_output(["conda", "list", "-n", name, "--json"], env=CLEAN_ENV))
        expected = json.loads((source / "installed-packages.json").read_text())
        def normalize(rows):
            return {r["name"].lower().replace("_", "-"): r["version"] for r in rows}
        distributions_equal = normalize(actual) == normalize(expected)
        (destination / "installed-packages.json").write_text(json.dumps(actual, indent=2) + "\n")
        for target in manifest["targets"]:
            if target["project"] == project:
                modules.append(probe_module(project, name, target, destination / "modules" / target["module"]))
    record = {"project": project, "environment": name, "steps": steps, "distribution_versions_equal": distributions_equal,
              "modules": modules, "passed": sum(m["status"] == "import_coverage_probe_passed" for m in modules),
              "module_count": sum(t["project"] == project for t in manifest["targets"]),
              "lock_source": str(source), "setup_passed": ready}
    record["ready"] = ready and distributions_equal and record["passed"] == record["module_count"]
    result_path.write_text(json.dumps(record, indent=2) + "\n")
    print(f"Rebuilt {project}: {record['passed']}/{record['module_count']}; versions_equal={distributions_equal}", flush=True)
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=[1, 2], default=2)
    args = parser.parse_args()
    index = json.loads(args.index.read_text())
    manifest = json.loads((ROOT / "artifacts/benchmarks/cm-py-full-v4.json").read_text())
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    rows = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(rebuild, project, ROOT / path, manifest, args.output): project for project, path in index.items()}
        for future in concurrent.futures.as_completed(futures):
            try:
                rows.append(future.result())
            except Exception as exc:
                row = {"project": futures[future], "ready": False, "error": repr(exc)}
                (args.output / futures[future] / "rebuild-error.json").write_text(json.dumps(row, indent=2) + "\n")
                rows.append(row)
                print(row, flush=True)
    (args.output / "summary.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    main()
