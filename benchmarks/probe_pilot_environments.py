"""Probe prepared pilot environments without exposing generator credentials."""

import argparse
import json
import pathlib
import subprocess

root = pathlib.Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(
    description="Read-only SUT imports and behavior smoke in bubblewrap"
)
parser.add_argument("--output", type=pathlib.Path, required=True, help="New output directory")
parser.add_argument("--environment", help="Override environment for clean reconstruction verification")
args = parser.parse_args()
if args.output.exists():
    parser.error("Output exists; preserve historical probes and choose a new directory")
args.output.mkdir(parents=True)
man = json.loads((root / "artifacts/benchmarks/cm-py-pilot-v2.json").read_text())
failed = False
for project, env in [
    ("codetiming", "adaptive-sut-codetiming"),
    ("python-string-utils", "adaptive-sut-stringutils"),
    ("flutils", "adaptive-sut-flutils"),
]:
    env = args.environment or env
    source = root / "artifacts/benchmarks/sources" / project
    out = args.output.resolve() / project
    out.mkdir(parents=True, exist_ok=True)
    mods = [t["module"] for t in man["targets"] if t["project"] == project]
    test = (
        'import importlib\nimport pytest\n@pytest.mark.parametrize("name", '
        + repr(mods)
        + ")\ndef test_import(name):\n    importlib.import_module(name)\n"
    )
    if project == "codetiming":
        test += "\ndef test_timer():\n    from codetiming import Timer\n    timer = Timer(logger=None)\n    timer.start()\n    assert timer.stop() >= 0\n"
    if project == "python-string-utils":
        test += '\ndef test_strings():\n    from string_utils.validation import is_email\n    assert is_email("user@example.com")\n    assert not is_email("not-an-email")\n'
    if project == "flutils":
        test += '\ndef test_strings():\n    from flutils.strutils import camel_to_underscore\n    assert camel_to_underscore("helloWorld") == "hello_world"\n'
    (out / "test_probe.py").write_text(test)
    cmd = [
        "bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--ro-bind",
        "/usr",
        "/usr",
        "--ro-bind",
        "/lib",
        "/lib",
        "--ro-bind",
        "/lib64",
        "/lib64",
        "--ro-bind",
        f"/root/miniconda3/envs/{env}",
        "/env",
        "--ro-bind",
        str(source),
        "/sut",
        "--bind",
        str(out),
        "/work",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--chdir",
        "/work",
        "--setenv",
        "PATH",
        "/env/bin:/usr/bin",
        "--setenv",
        "HOME",
        "/tmp",
        "--setenv",
        "PYTHONPATH",
        "/sut",
        "--setenv",
        "PYTHONDONTWRITEBYTECODE",
        "1",
        "--setenv",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD",
        "1",
        "/env/bin/python",
        "-m",
        "slipcover",
        "--branch",
        "--json",
        "--source",
        "/sut",
        "--out",
        "/work/coverage.json",
        "-m",
        "pytest",
        "-q",
        "-c",
        "/dev/null",
        "-p",
        "no:cacheprovider",
        "/work/test_probe.py",
    ]
    result = subprocess.run(
        cmd, capture_output=True, text=True, timeout=90, env={"PATH": "/usr/bin:/bin"}
    )
    (out / "stdout.txt").write_text(result.stdout)
    (out / "stderr.txt").write_text(result.stderr)
    (out / "result.json").write_text(
        json.dumps(
            {
                "project": project,
                "environment": env,
                "command": cmd,
                "returncode": result.returncode,
                "modules": mods,
                "scope": "module imports plus one handwritten behavior smoke; not full upstream tests or full benchmark environment acceptance",
            },
            indent=2,
        )
        + "\n"
    )
    failed = failed or result.returncode != 0
    print(project, result.returncode, result.stdout[-2500:], result.stderr[-500:])

raise SystemExit(1 if failed else 0)
