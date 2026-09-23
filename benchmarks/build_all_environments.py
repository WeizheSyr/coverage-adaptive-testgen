"""Bounded bulk Conda preparation and isolated per-module import/coverage probes.

Never executes model calls. Existing source and artifacts are read-only. Each
run uses a new output directory; finished project receipts support resume.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import signal
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN_ENV = {key: value for key, value in os.environ.items() if key in {
    "PATH", "HOME", "LANG", "LC_ALL", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"}}


def run_command(command: list[str], output: Path, timeout: int = 300) -> int:
    with output.with_suffix(".stdout").open("w") as stdout, output.with_suffix(".stderr").open("w") as stderr:
        process = subprocess.Popen(command, stdout=stdout, stderr=stderr, env=CLEAN_ENV,
                                   start_new_session=True)
        try:
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            stderr.write("\nPreparation timeout; process group killed\n")
            return 124


def probe_module(project: str, env: str, target: dict, output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    source = ROOT / "artifacts/benchmarks/sources" / project
    module = target["module"]
    (output / "test_import.py").write_text(
        f"import importlib\ndef test_import():\n    importlib.import_module({module!r})\n")
    package_path = "/sut/" + target["source_root"]
    command = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session",
               "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib",
               "--ro-bind", "/lib64", "/lib64", "--ro-bind",
               str(Path.home() / "miniconda3/envs" / env), "/env",
               "--ro-bind", str(source), "/sut", "--bind", str(output), "/work",
               "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--chdir", "/work",
               "--setenv", "PATH", "/env/bin:/usr/bin", "--setenv", "HOME", "/tmp",
               "--setenv", "PYTHONPATH", package_path,
               "--setenv", "PYTHONDONTWRITEBYTECODE", "1", "--setenv", "PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1",
               "/env/bin/python", "-m", "slipcover", "--branch", "--json",
               "--source", "/sut/" + str(Path(target["file"]).parent), "--out", "/work/coverage.json",
               "-m", "pytest", "-q", "-c", "/dev/null", "-p", "no:cacheprovider", "/work/test_import.py"]
    start = time.monotonic()
    with (output / "stdout.txt").open("w") as stdout, (output / "stderr.txt").open("w") as stderr:
        try:
            result = subprocess.run(command, stdout=stdout, stderr=stderr, env={"PATH": "/usr/bin:/bin"}, timeout=30)
            returncode = result.returncode
        except subprocess.TimeoutExpired:
            returncode = 124
    coverage = json.loads((output / "coverage.json").read_text()) if (output / "coverage.json").exists() else {}
    target_file = "/sut/" + target["file"]
    files = coverage.get("files", {})
    metrics = files.get(target_file)
    if metrics is None:
        metrics = next((v for k, v in files.items() if k.endswith(target_file.removeprefix("/sut"))), None)
    record = {"target_id": target["target_id"], "project": project, "module": module,
              "environment": env, "source_sha256": target["source_sha256"], "command": command,
              "returncode": returncode, "elapsed_seconds": time.monotonic() - start,
              "import_passed": returncode == 0,
              "target_coverage_present": metrics is not None,
              "coverage_denominator": {"lines": len(metrics.get("executed_lines", [])) + len(metrics.get("missing_lines", [])),
                                       "branches": len(metrics.get("executed_branches", [])) + len(metrics.get("missing_branches", []))} if metrics else None,
              "status": "import_coverage_probe_passed" if returncode == 0 and metrics is not None else "probe_failed",
              "scope": "Import compatibility and SlipCover target denominator availability, not generation effectiveness or full upstream tests"}
    (output / "result.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def prepare_project(project: str, dependencies: dict, manifest: dict, destination: Path, env_suffix: str = "full-v1") -> dict:
    output = destination / project
    output.mkdir(parents=True, exist_ok=True)
    receipt = output / "project-result.json"
    if receipt.exists():
        return json.loads(receipt.read_text())
    targets = [target for target in manifest["targets"] if target["project"] == project]
    env = "adaptive-sut-" + project.lower().replace("_", "-") + "-" + env_suffix
    requirements = dependencies["common"] + dependencies["projects"][project]
    requirements_file = output / "runtime-requirements.txt"
    requirements_file.write_text("\n".join(requirements) + "\n")
    existing = json.loads(subprocess.check_output(["conda", "env", "list", "--json"], env=CLEAN_ENV))
    steps = []
    if not any(Path(p).name == env for p in existing["envs"]):
        cmd = ["conda", "create", "-n", env, "--clone", "adaptive-sut-codetiming", "-y", "-q"]
        steps.append({"command": cmd, "returncode": run_command(cmd, output / "create")})
    if not steps or steps[-1]["returncode"] == 0:
        cmd = ["conda", "run", "-n", env, "python", "-m", "pip", "install", "-r", str(requirements_file)]
        steps.append({"command": cmd, "returncode": run_command(cmd, output / "install")})
        if steps[-1]["returncode"] == 0:
            cmd = ["conda", "run", "-n", env, "python", "-m", "pip", "check"]
            steps.append({"command": cmd, "returncode": run_command(cmd, output / "pip-check")})
    ready = all(step["returncode"] == 0 for step in steps)
    module_results = []
    if ready:
        for target in targets:
            module_results.append(probe_module(project, env, target, output / "modules" / target["module"]))
        for filename, cmd in [
            ("conda-linux-64-explicit.txt", ["conda", "list", "-n", env, "--explicit"]),
            ("pip-freeze.txt", ["conda", "run", "-n", env, "python", "-m", "pip", "freeze", "--all"]),
        ]:
            (output / filename).write_text(subprocess.check_output(cmd, env=CLEAN_ENV, text=True))
        packages = json.loads(subprocess.check_output(["conda", "list", "-n", env, "--json"], env=CLEAN_ENV))
        (output / "pip-requirements.txt").write_text("".join(f"{p['name']}=={p['version']}\n" for p in packages if p["channel"] == "pypi"))
        (output / "installed-packages.json").write_text(json.dumps(packages, indent=2) + "\n")
    record = {"project": project, "environment": env, "steps": steps, "install_passed": ready,
              "modules": module_results, "module_count": len(targets),
              "passed": sum(m["status"] == "import_coverage_probe_passed" for m in module_results),
              "source_commit": manifest["commit"], "requirements_sha256": hashlib.sha256(requirements_file.read_bytes()).hexdigest(),
              "status": "probe_complete" if ready else "setup_failed"}
    receipt.write_text(json.dumps(record, indent=2) + "\n")
    print(f"{project}: {record['status']}, {record['passed']}/{len(targets)} modules pass", flush=True)
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--projects", nargs="*")
    parser.add_argument("--environment-suffix", default="full-v1")
    parser.add_argument("--workers", type=int, choices=[1, 2], default=2)
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    dependencies = json.loads((ROOT / "benchmarks/runtime-dependencies.json").read_text())
    manifest = json.loads((ROOT / "artifacts/benchmarks/cm-py-full-v4.json").read_text())
    projects = args.projects or list(dependencies["projects"])
    records = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(prepare_project, p, dependencies, manifest, args.output, args.environment_suffix): p for p in projects}
        for future in concurrent.futures.as_completed(futures):
            project = futures[future]
            try:
                records.append(future.result())
            except Exception as exc:
                record = {"project": project, "status": "orchestration_failed", "error": repr(exc)}
                (args.output / project / "orchestration-error.json").write_text(json.dumps(record, indent=2) + "\n")
                records.append(record)
                print(record, flush=True)
    (args.output / "summary.json").write_text(json.dumps(records, indent=2) + "\n")


if __name__ == "__main__":
    main()
