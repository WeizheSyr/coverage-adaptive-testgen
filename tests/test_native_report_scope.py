"""Do not turn unavailable native candidate observations into zero counts."""
import csv
import json

import pytest

from adaptive_testgen.evaluation import build_report, write_report
from adaptive_testgen.schema import Coverage, Target, stable_hash


def native_result(path):
    config = {"project_root": "project", "target_file": "sut.py", "strategy": "coverup_native"}
    initial = Coverage({Target("sut.py", 1)})
    final = Coverage(initial.universe, initial.universe)
    result = {
        "schema_version": 1, "run_id": "preserved-native-id", "config": config,
        "fingerprints": {"config": stable_hash(config), "project": {"sut.py": "source"}},
        "initial_coverage": initial.to_dict(), "coverage": final.to_dict(), "valid": True,
        "final_execution": {"outcome": "passed", "coverage": final.to_dict()},
        "stop_reason": "native_complete", "wall_seconds": 1, "candidates": [],
        "accepted_count": None, "candidate_validity_scope": "unavailable_native_candidate_observations",
        "baseline_kind": "coverup_native", "baseline_generation_provenance": {"artifact_sha256": "original"},
        "native_accepted_test_files": ["test_native_1.py", "test_native_2.py"],
    }
    path.write_text(json.dumps(result))
    return result


def test_native_observations_remain_na_in_json_and_csv(tmp_path):
    path = tmp_path / "result.json"
    native_result(path)
    report = build_report([path], expected_run_ids=["preserved-native-id"])
    row = report["runs"][0]
    assert row["accepted_count"] is None
    assert row["validity"]["candidate_count"] is None
    assert row["validity"]["passed_candidates"] is None
    assert row["validity"]["candidate_execution_validity"] is None
    assert row["line"]["rate"] == 1
    assert row["native_accepted_test_file_count"] == 2
    assert report["completion"]["expected_count"] == 1
    write_report(report, tmp_path / "report", plots=False)
    with (tmp_path / "report/runs.csv").open() as stream:
        flat = next(csv.DictReader(stream))
    assert flat["candidate_count"] == flat["accepted_count"] == ""
    assert flat["native_accepted_test_file_count"] == "2"
    assert "unavailable" in flat["validity_na_reason"]


@pytest.mark.parametrize("change", [
    {"accepted_count": 0}, {"candidates": [{"accepted": True}]},
    {"baseline_kind": "engine"}, {"baseline_generation_provenance": {}},
    {"candidate_validity_scope": "ignore_bad_counts"},
])
def test_native_scope_cannot_bypass_candidate_integrity(tmp_path, change):
    path = tmp_path / "result.json"
    result = native_result(path)
    result.update(change)
    path.write_text(json.dumps(result))
    with pytest.raises(ValueError, match="native candidate"):
        build_report([path])


def test_regular_results_still_require_count_agreement(tmp_path):
    path = tmp_path / "result.json"
    result = native_result(path)
    del result["candidate_validity_scope"]
    del result["baseline_kind"]
    result["accepted_count"] = 2
    path.write_text(json.dumps(result))
    with pytest.raises(ValueError, match="Accepted count"):
        build_report([path])


def test_native_failed_final_suite_keeps_metrics_invalid(tmp_path):
    path = tmp_path / "result.json"
    result = native_result(path)
    result["valid"] = False
    result["final_execution"]["outcome"] = "unstable"
    path.write_text(json.dumps(result))
    row = build_report([path])["runs"][0]
    assert row["line"]["rate"] is None
    assert row["line"]["na_reason"] == "final_suite_invalid"
    assert row["native_accepted_test_file_count"] == 2
