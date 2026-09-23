import json
from pathlib import Path

import pytest

from adaptive_testgen.benchmarks import prepare
from adaptive_testgen.benchmarks.baselines import (
    coverup_command,
    diagnose_pynguin,
    pynguin_command,
)

MANIFESTS = Path(__file__).parents[1] / "benchmarks" / "manifests"


def test_actual_upstream_suite_identity():
    targets = prepare.load_targets(MANIFESTS)
    assert sum(t["suite"] == "CM" for t in targets) == 425
    assert sum(t["suite"] == "PY" for t in targets) == 84
    assert len({t["project"] for t in targets}) == 24


def test_manifest_corruption_rejected(tmp_path):
    for name in prepare.CSV_HASHES:
        (tmp_path / name).write_bytes((MANIFESTS / name).read_bytes())
    with (tmp_path / "cm_modules.csv").open("ab") as stream:
        stream.write(b"\n")
    with pytest.raises(ValueError, match="checksum"):
        prepare.load_targets(tmp_path)


def test_resolution_and_predefined_strata(tmp_path):
    package = tmp_path / "lib" / "demo"
    package.mkdir(parents=True)
    source = package / "__init__.py"
    source.write_text("class C:\n    def f(self, x):\n        if x and x > 1:\n            return 1\n        return 0\n\n" +
                      "def long():\n" + "    x = 1\n" * 50 + "    return x\n")
    assert prepare.resolve_module(tmp_path, "lib", "demo") == source
    records = prepare.method_records(source)
    assert records[0]["qualname"] == "C.f"
    assert records[0]["decision_complexity"] == 3
    assert records[0]["stratum"] == "ordinary"
    assert records[1]["stratum"] == "complex"


def test_download_blob_integrity_and_resume(tmp_path, monkeypatch):
    payload = b"def f():\n    return 1\n"
    tree = {"sha": "a" * 40, "truncated": False, "tree": [
        {"type": "blob", "mode": "100644", "path": "demo.py", "sha": prepare.git_blob_hash(payload)},
        {"type": "blob", "mode": "120000", "path": "link", "sha": "b" * 40}]}
    metadata = {"projects": {"demo": {"tree_sha": "a" * 40, "path": "replication/test-apps/demo"}}}
    monkeypatch.setattr(prepare, "_get", lambda url: json.dumps(tree).encode() if "api.github" in url else payload)
    prepare.download_project("demo", metadata, tmp_path)
    prepare.download_project("demo", metadata, tmp_path)
    receipt = prepare.verify_project(tmp_path / "demo", "a" * 40)
    assert receipt["excluded"][0]["reason"] == "symlink_or_submodule"
    (tmp_path / "demo/demo.py").write_text("changed")
    with pytest.raises(ValueError, match="Modified"):
        prepare.verify_project(tmp_path / "demo", "a" * 40)
    with pytest.raises(ValueError, match="Modified"):
        prepare.download_project("demo", metadata, tmp_path)


def test_missing_projects_remain_explicit_and_freeze_never_overwrites(tmp_path):
    output = tmp_path / "frozen.json"
    result = prepare.freeze(MANIFESTS, tmp_path / "sources", output)
    assert len(result["targets"]) == 509
    assert not result["ready_for_experiment"]
    assert all(t["status"] == "unprepared" for t in result["targets"])
    with pytest.raises(FileExistsError):
        prepare.freeze(MANIFESTS, tmp_path / "sources", output)


def test_baselines_preserve_budget_units_and_diagnostics(tmp_path):
    command = coverup_command(Path("python"), tmp_path, tmp_path, tmp_path)
    assert "--repeat-tests" in command
    assert "--budget" not in command
    command = pynguin_command(Path("python"), tmp_path, "demo.mod", tmp_path, 30, 4)
    assert command[-4:] == ["--maximum-search-time", "30", "--seed", "4"]
    assert diagnose_pynguin(1, "", "ModuleNotFoundError") ["import_failure_hint"]
    assert diagnose_pynguin(0, "", "")["coverage"] is None
    assert diagnose_pynguin(-9, "", "")["category"] == "signal"
    assert diagnose_pynguin(-9, "", "", timed_out=True)["category"] == "timeout"


def test_path_escape_rejected(tmp_path):
    with pytest.raises(ValueError, match="Unsafe"):
        prepare._safe_child(tmp_path, "../secret")


def test_source_only_exclusions_record_original_identity(tmp_path, monkeypatch):
    payload = b"x = 1\n"
    tree = {"sha": "a" * 40, "truncated": False, "tree": [
        {"type": "blob", "mode": "100644", "path": name, "sha": prepare.git_blob_hash(payload)}
        for name in ["src/demo.py", "tests/test_demo.py", "docs/guide.txt"]]}
    metadata = {"projects": {"demo": {"tree_sha": "a" * 40, "path": "replication/test-apps/demo"}}}
    monkeypatch.setattr(prepare, "_get", lambda url: json.dumps(tree).encode() if "api.github" in url else payload)
    prepare.download_project("demo", metadata, tmp_path, source_only=True)
    receipt = prepare.verify_project(tmp_path / "demo", "a" * 40)
    assert [f["path"] for f in receipt["files"]] == ["src/demo.py"]
    assert len(receipt["excluded"]) == 2
    assert not (tmp_path / "demo/tests").exists()


def test_first_download_rejects_corrupt_blob(tmp_path, monkeypatch):
    tree = {"sha": "a" * 40, "truncated": False, "tree": [
        {"type": "blob", "mode": "100644", "path": "demo.py", "sha": "b" * 40}]}
    metadata = {"projects": {"demo": {"tree_sha": "a" * 40, "path": "replication/test-apps/demo"}}}
    monkeypatch.setattr(prepare, "_get", lambda url: json.dumps(tree).encode() if "api.github" in url else b"corrupt")
    with pytest.raises(ValueError, match="blob mismatch"):
        prepare.download_project("demo", metadata, tmp_path)
    assert not (tmp_path / "demo/demo.py").exists()
    assert not (tmp_path / "demo/.adaptive-source-receipt.json").exists()


def test_environment_requirements_follow_csv_source_root(tmp_path):
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib/package2.txt").write_text("pytest==7.1.2\n")
    plan = prepare.environment_plan("demo", tmp_path, "lib")
    assert plan["upstream_requirements"] == "lib/package2.txt"
    assert plan["requirements_sha256"] == prepare.digest(b"pytest==7.1.2\n")


def test_static_environment_survey_reports_hazards_without_claiming_failure(tmp_path):
    from adaptive_testgen.benchmarks.environments import survey
    root = tmp_path / "demo" / "lib"
    root.mkdir(parents=True)
    (root / "demo.py").write_text("from collections import Mapping\nfrom external_pkg import A\n")
    (root / "package2.txt").write_text("pytest==7.1.2\nslipcover==1.0.15\n")
    manifest = {"commit": prepare.COMMIT, "targets": [{"project": "demo", "source_root": "lib",
                "module": "demo", "file": "lib/demo.py", "status": "source_ready_environment_unverified"}]}
    result = survey(manifest, tmp_path)["projects"][0]
    assert result["external_import_candidates"] == ["external_pkg"]
    assert result["static_hazards"][0]["kind"] == "legacy_collections_abc_import"
    assert result["environment_status"] == "not_validated_by_this_survey"
    assert len(result["harness_pin_conflicts"]) == 2


def test_environment_builder_preserves_existing_environment(tmp_path, monkeypatch):
    from adaptive_testgen.benchmarks import environments
    monkeypatch.setattr(environments.subprocess, "check_output", lambda *args, **kwargs:
                        json.dumps({"envs": ["/conda/envs/existing"]}))
    with pytest.raises(ValueError, match="exists"):
        environments.build_project("demo", "existing", tmp_path / "requirements.txt", tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_bulk_probe_uses_directory_source_and_checks_target_coverage(tmp_path, monkeypatch):
    import importlib.util
    import subprocess

    script = Path(__file__).parents[1] / "benchmarks/build_all_environments.py"
    spec = importlib.util.spec_from_file_location("bulk_benchmark_probe", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    out = tmp_path / "probe"

    def fake_run(command, **kwargs):
        assert command[command.index("--source") + 1] == "/sut/pkg"
        assert "OPENAI_API_KEY" not in kwargs["env"]
        (out / "coverage.json").write_text(json.dumps({"files": {"/sut/pkg/demo.py": {
            "executed_lines": [1], "missing_lines": [2],
            "executed_branches": [], "missing_branches": [[1, 2], [1, 3]]}}}))
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    target = {"module": "pkg.demo", "target_id": "CM:demo:pkg.demo", "source_root": "",
              "file": "pkg/demo.py", "source_sha256": "a" * 64}
    result = module.probe_module("demo", "env", target, out)
    assert result["status"] == "import_coverage_probe_passed"
    assert result["coverage_denominator"] == {"lines": 2, "branches": 2}


def test_environment_manifest_rechecks_source_and_rebuild_evidence(tmp_path, monkeypatch):
    import importlib.util
    import sys

    script = Path(__file__).parents[1] / "benchmarks/freeze_environment_manifest.py"
    spec = importlib.util.spec_from_file_location("freeze_environment_evidence", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    sut = tmp_path / "artifacts/benchmarks/sources/demo/demo.py"
    sut.parent.mkdir(parents=True)
    sut.write_text("x = 1\n")
    sha = prepare.digest(sut.read_bytes())
    target = {"project": "demo", "module": "demo", "file": "demo.py", "target_id": "CM:demo:demo", "source_sha256": sha}
    source = tmp_path / "source.json"
    source.write_text(json.dumps({"projects": {"demo": {}}, "targets": [target]}))
    directory = tmp_path / "locks"
    directory.mkdir()
    for name in ["conda-linux-64-explicit.txt", "pip-requirements.txt", "pip-freeze.txt", "runtime-requirements.txt"]:
        (directory / name).write_text("lock")
    probe = {"target_id": target["target_id"], "source_sha256": sha,
             "coverage_denominator": {"lines": 1, "branches": 0},
             "status": "import_coverage_probe_passed", "import_passed": True}
    (directory / "project-result.json").write_text(json.dumps({"environment": "test-env", "modules": [probe]}))
    rebuild = tmp_path / "rebuild/demo"
    rebuild.mkdir(parents=True)
    (rebuild / "rebuild-result.json").write_text(json.dumps({"modules": [probe], "ready": True, "distribution_versions_equal": True}))
    for location in [directory, rebuild]:
        (location / "modules/demo").mkdir(parents=True)
        (location / "modules/demo/coverage.json").write_text(json.dumps({"files": {"/sut/demo.py": {
            "executed_lines": [1], "missing_lines": [], "executed_branches": [], "missing_branches": []}}}))
    index = tmp_path / "index.json"
    index.write_text(json.dumps({"demo": "locks"}))

    def freeze_to(name):
        out = tmp_path / name
        monkeypatch.setattr(sys, "argv", ["freeze", "--source-manifest", str(source), "--environment-index", str(index),
                                        "--reconstruction", str(rebuild.parent), "--output", str(out)])
        module.main()
        return json.loads(out.read_text())

    assert freeze_to("first.json")["environment_validation"]["all_passed"]
    sut.write_text("x = 2\n")
    assert not freeze_to("changed.json")["environment_validation"]["all_passed"]
