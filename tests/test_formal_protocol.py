"""Offline checks for a proposed matrix; no campaign creation or model calls."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location("build_experiment", ROOT / "scripts/build-experiment.py")
assert SPEC is not None and SPEC.loader is not None
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


def sample_manifest():
    return {"environment_validation": {"all_passed": True}, "environments": {"demo": {"environment": "demo-env"}},
            "targets": [{"project": "demo", "suite": "CM", "module": "demo." + name,
                         "file": f"lib/demo/{name}.py", "source_root": "lib", "source_sha256": "a" * 64,
                         "target_id": f"CM:demo:demo.{name}",
                         "methods": [{"stratum": "complex"}] if name == "first" else [],
                         "runtime_validation": {"passed": True, "stable_target_universe": True,
                                                "environment": "demo-env", "target_universe_sha256": "b" * 64}}
                        for name in ["first", "second"]]}


def protocol():
    return json.loads((ROOT / "configs/formal-protocol.json").read_text())


def test_matrix_whole_modules_unique_independent_and_correct_budget(tmp_path):
    matrix = builder.build_matrix(sample_manifest(), protocol(), source_directory=tmp_path,
                                  conda_envs=tmp_path / "envs", verify_files=False)
    assert matrix["run_count"] == 2 * 4 * 3 * 2
    assert matrix["required_sum_run_usd_ceilings"] == 0.96
    assert len({row["config_sha256"] for row in matrix["run_provenance"]}) == matrix["run_count"]
    for run in matrix["runs"]:
        assert run["qualname"] is None
        assert run["initial_tests"] is None and run["history_seed"] is None
        assert run["project_root"] == str(tmp_path / "demo/lib")
        assert run["target_file"].startswith("demo/")
        assert run["max_rounds"] == 20 and run["max_calls"] == 40 and run["wall_seconds"] == 600
    assert matrix["dry_run_only"] and matrix["requires_separate_authorization"]
    assert not matrix["formal_run_started"]
    assert [item["labels"]["complexity"] for item in matrix["target_metadata"]] == ["complex", "no_callable"]


def test_subset_budget_does_not_authorize_launch(tmp_path):
    matrix = builder.build_matrix(sample_manifest(), protocol(), source_directory=tmp_path,
                                  conda_envs=tmp_path, budgets=["0.005", "0.015"], repeats=1,
                                  modules=["demo.first"], verify_files=False)
    assert matrix["run_count"] == 8
    assert matrix["required_sum_run_usd_ceilings"] == 0.08
    assert matrix["dry_run_only"]
    assert 509 * 4 * 3 * sum(protocol()["independent_usd_budgets"]) == pytest.approx(244.32)


def test_bad_budgets_and_unverified_targets_are_rejected(tmp_path):
    for budgets in [[0], ["NaN"], ["Infinity"], [".01", "0.010"]]:
        with pytest.raises(ValueError):
            builder.build_matrix(sample_manifest(), protocol(), source_directory=tmp_path,
                                 conda_envs=tmp_path, budgets=budgets, verify_files=False)
    manifest = sample_manifest()
    manifest["targets"][0]["runtime_validation"]["passed"] = False
    with pytest.raises(ValueError, match="Unverified"):
        builder.build_matrix(manifest, protocol(), source_directory=tmp_path, conda_envs=tmp_path, verify_files=False)


def test_ledger_inspection_never_creates_or_mutates_ledger(tmp_path):
    campaign = tmp_path / "campaign.json"
    ledger = tmp_path / "uncreated" / "ledger.json"
    campaign.write_text(json.dumps({"ledger": "uncreated/ledger.json", "max_usd": 200,
                                    "campaign_id": "implementation", "authorization": "implementation only"}))
    missing = builder.campaign_headroom(campaign)
    assert missing["available_usd"] is None and not ledger.parent.exists()
    ledger.parent.mkdir()
    ledger.write_text(json.dumps({"limits": {"usd": 200}, "requests": {
        "a": {"status": "completed", "actual_usd": 1.25},
        "b": {"status": "pending", "reserved_usd": 2},
        "c": {"status": "unknown", "reserved_usd": 3}}}))
    before = ledger.read_bytes()
    result = builder.campaign_headroom(campaign)
    assert result["available_usd"] == 193.75
    assert result["pending_unknown_reserved_usd"] == 5
    assert not result["ledger_created_or_modified"]
    assert ledger.read_bytes() == before
    assert not ledger.with_suffix(".lock").exists()


def test_module_stratum_uses_all_manifested_methods_and_explicit_empty_group(tmp_path):
    manifest = sample_manifest()
    manifest["targets"][0]["methods"] = [{"stratum": "ordinary"}, {"stratum": "complex"}]
    manifest["targets"][1]["methods"] = [{"stratum": "ordinary"}]
    matrix = builder.build_matrix(manifest, protocol(), source_directory=tmp_path,
                                  conda_envs=tmp_path, verify_files=False)
    assert [item["labels"]["complexity"] for item in matrix["target_metadata"]] == ["complex", "ordinary"]
    assert all(item["qualname"] is None for item in matrix["target_metadata"])
