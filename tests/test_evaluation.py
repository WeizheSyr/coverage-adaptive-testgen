import json
from copy import deepcopy

import pytest

from adaptive_testgen.evaluation import build_report, write_report
from adaptive_testgen.runtime.budget import BudgetLedger
from adaptive_testgen.schema import Coverage, Target, Usage, stable_hash


def result(path, project, variant, covered, total=4, repeat=0, *, valid=True, model="replay"):
    config = {
        "project_root": project,
        "target_file": "sut.py",
        "qualname": "f",
        "strategy": variant,
        "history": "reset",
        "dependencies": "prefetch",
        "repeat": repeat,
        "budget_label": "test",
        "model_identity": model,
    }
    universe = {Target("sut.py", n + 1) for n in range(total)}
    final = Coverage(universe, {Target("sut.py", n + 1) for n in range(covered)})
    execution = {"outcome": "passed" if valid else "unstable", "coverage": final.to_dict()}
    value = {
        "schema_version": 1,
        "run_id": stable_hash(config)[:24],
        "config": config,
        "fingerprints": {
            "config": stable_hash(config),
            "project": {"sut.py": project},
            "environment": "env",
        },
        "valid": valid,
        "stop_reason": "round_limit",
        "coverage": final.to_dict(),
        "initial_coverage": Coverage(universe).to_dict(),
        "final_execution": execution,
        "candidates": [],
        "contexts": [],
        "accepted_count": 0,
        "wall_seconds": 2.0,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))
    return value


def test_known_macro_micro_initial_new_and_na(tmp_path):
    paths = [tmp_path / str(n) / "result.json" for n in range(3)]
    result(paths[0], "p1", "cfg", 2, 4)
    result(paths[1], "p2", "cfg", 2, 2)
    result(paths[2], "p3", "cfg", 0, 5, valid=False)
    report = build_report(paths)
    summary = report["summaries"][0]
    assert summary["line"]["macro"] == 0.75
    assert summary["line"]["micro"] == pytest.approx(4 / 6)
    assert summary["line"]["initial_macro"] == 0
    assert summary["line"]["new_macro"] == 0.75
    assert summary["line"]["n"] == 2
    assert summary["branch"]["macro"] is None
    assert summary["branch"]["n"] == 0
    invalid = next(row for row in report["runs"] if not row["valid"])
    assert invalid["line"]["covered"] is None
    assert invalid["cost"]["actual_usd"] is None
    assert summary["excluded_run_ids"] == [invalid["run_id"]]


def test_project_cluster_pairing_preserves_repeats_and_determinism(tmp_path):
    paths = []
    for project, repeats in [("p1", 4), ("p2", 1)]:
        for repeat in range(repeats):
            for variant, covered in [("full", 1), ("cfg", 3 if project == "p1" else 2)]:
                path = tmp_path / f"{project}_{repeat}_{variant}" / "result.json"
                result(path, project, variant, covered, repeat=repeat)
                paths.append(path)
    report = build_report(paths, bootstrap_samples=300, seed=12)
    pair = report["paired"][0]["line"]
    assert pair["project_n"] == 2
    assert pair["paired_run_n"] == 5
    assert abs(pair["project_macro_difference"]) == pytest.approx(0.375)
    assert abs(pair["paired_run_mean_difference"]) == pytest.approx(0.45)
    assert report == build_report(list(reversed(paths)), bootstrap_samples=300, seed=12)
    assert pair["ci95"] is not None


def test_no_pooling_models_or_single_project_fake_ci(tmp_path):
    paths = []
    for variant, model in [("full", "a"), ("cfg", "a"), ("dependency", "b")]:
        path = tmp_path / variant / "result.json"
        result(path, "p1", variant, 2, model=model)
        paths.append(path)
    report = build_report(paths)
    assert len(report["summaries"]) == 3
    assert len(report["paired"]) == 1
    assert report["paired"][0]["line"]["ci95"] is None


def test_duplicate_ids_and_conflicting_paired_source_rejected(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    result(a, "p1", "full", 1)
    with pytest.raises(ValueError, match="Duplicate run"):
        build_report([a, a])
    value = result(b, "p1", "cfg", 2)
    value["fingerprints"]["project"] = {"sut.py": "changed"}
    b.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="Conflicting paired input"):
        build_report([a, b])


def test_config_and_checkpoint_hashes_are_verified(tmp_path):
    path = tmp_path / "result.json"
    value = result(path, "p1", "cfg", 2)
    state = {"result": value}
    checkpoint = {"schema_version": 1, "state": state, "sha256": stable_hash(state)}
    (tmp_path / "checkpoint.json").write_text(json.dumps(checkpoint))
    build_report([path])
    changed = deepcopy(value)
    changed["wall_seconds"] = 99
    path.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="differs"):
        build_report([path])


def test_all_requests_including_tools_retry_unknown_and_summary_cost(tmp_path):
    path = tmp_path / "r" / "result.json"
    value = result(path, "p1", "cfg", 2)
    ledger_path = tmp_path / "ledger.json"
    ledger = BudgetLedger(ledger_path, 1)
    for purpose in ("generation", "get_info", "summary"):
        request = ledger.reserve(20, 20, purpose=purpose, run_id=value["run_id"])
        ledger.settle(request, Usage(10, 5))
    request = ledger.reserve(20, 20, purpose="generation", run_id=value["run_id"])
    ledger.unknown(request)
    report = build_report([path], ledger_paths=(ledger_path,))
    cost = report["runs"][0]["cost"]
    assert cost["calls"] == 4
    assert cost["unknown_calls"] == 1
    assert cost["actual_usd"] == pytest.approx(0.0000105)
    assert cost["reserved_usd"] > 0
    assert cost["calls_by_purpose"] == {"generation": 2, "get_info": 1, "summary": 1}
    assert cost["input_tokens_known"] == 30


def test_repair_validity_denominators_and_safe_exports(tmp_path):
    path = tmp_path / "r" / "result.json"
    value = result(path, "p1", "cfg", 2)
    value["candidates"] = [
        {"round": 0, "session": 0, "outcome": "syntax", "accepted": False},
        {
            "round": 1,
            "session": 0,
            "outcome": "assertion",
            "accepted": False,
            "execution": {"passed": 1, "collected": 2},
        },
        {
            "round": 2,
            "session": 0,
            "outcome": "passed",
            "accepted": False,
            "execution": {"passed": 2, "collected": 2},
        },
    ]
    path.write_text(json.dumps(value))
    report = build_report([path])
    validity = report["runs"][0]["validity"]
    assert validity["candidate_execution_validity"] == pytest.approx(1 / 3)
    assert validity["test_case_pass_fraction"] == 0.75
    assert validity["by_stage"]["initial"]["outcomes"] == {"syntax": 1}
    assert validity["by_stage"]["format_repair"]["outcomes"] == {"assertion": 1}
    assert validity["by_stage"]["runtime_repair"]["outcomes"] == {"passed": 1}
    outputs = write_report(report, tmp_path / "report")
    assert len(outputs) == 4
    assert (tmp_path / "report" / "runs.csv").read_text().startswith("run_id,")
    with pytest.raises(FileExistsError):
        write_report(report, tmp_path / "report")


def test_module_names_are_target_identity_not_separate_protocol(tmp_path):
    paths = []
    for number, project in enumerate(("p1", "p2")):
        for variant in ("full", "cfg"):
            path = tmp_path / f"{project}-{variant}.json"
            value = result(path, project, variant, 1 if variant == "full" else 2)
            value["config"]["module_name"] = f"package.module_{number}"
            value["fingerprints"]["config"] = stable_hash(value["config"])
            path.write_text(json.dumps(value))
            paths.append(path)
    report = build_report(paths)
    assert len(report["paired"]) == 1
    assert report["paired"][0]["line"]["project_n"] == 2


def test_repeat_variability_is_within_fixed_task_and_preserves_missingness(tmp_path):
    paths = []
    for repeat, covered in enumerate([0, 2, 4]):
        path = tmp_path / str(repeat) / "result.json"
        result(path, "p1", "cfg", covered, repeat=repeat)
        paths.append(path)
    path = tmp_path / "single/result.json"
    result(path, "p2", "cfg", 1)
    paths.append(path)
    report = build_report(paths)
    cells = {cell["project"]: cell for cell in report["repeat_variability"]}
    metric = cells["p1"]["metrics"]["line_rate"]
    assert metric["n"] == 3 and metric["mean"] == 0.5
    assert metric["sample_sd"] == 0.5
    assert metric["median"] == 0.5 and metric["min"] == 0 and metric["max"] == 1
    assert [observation["repeat"] for observation in metric["observations"]] == [0, 1, 2]
    assert cells["p2"]["metrics"]["line_rate"]["sample_sd"] is None
    assert cells["p1"]["metrics"]["branch_rate"]["n"] == 0
    assert len(cells["p1"]["metrics"]["branch_rate"]["excluded"]) == 3
    assert cells["p1"]["metrics"]["actual_usd"]["mean"] is None
    write_report(report, tmp_path / "report")
    assert "sample_sd" in (tmp_path / "report/repeat_variability.csv").read_text()


def test_registered_zero_request_run_has_evidenced_zero_cost(tmp_path):
    path = tmp_path / "result.json"
    value = result(path, "p1", "cfg", 0)
    ledger_path = tmp_path / "ledger.json"
    ledger = BudgetLedger(ledger_path, 1)
    ledger.configure_run(value["run_id"], max_usd=0.001, max_calls=1, max_tokens=100, wall_seconds=10)
    report = build_report([path], ledger_paths=(ledger_path,))
    cost = report["runs"][0]["cost"]
    assert cost["actual_usd"] == 0 and cost["reserved_usd"] == 0
    assert cost["calls"] == 0 and cost["cost_na_reason"] is None
    assert "registered" in cost["zero_request_evidence"]
    assert report["repeat_variability"][0]["metrics"]["actual_usd"]["mean"] == 0


def test_generic_labels_support_predeclared_subgroup_comparison(tmp_path):
    paths = []
    for project in ["p1", "p2"]:
        for variant in ["full", "cfg"]:
            path = tmp_path / f"{project}-{variant}.json"
            result(path, project, variant, 2)
            paths.append(path)
    report = build_report(paths, target_metadata={("p1", "sut.py", "f"): {"complexity": "complex"},
                                                   ("p2", "sut.py", "f"): {"complexity": "ordinary"}})
    assert {group["value"] for group in report["subgroups"]} == {"complex", "ordinary"}
    for group in report["subgroups"]:
        assert group["runs"] == 2 and len(group["summaries"]) == 2
        assert group["paired"][0]["line"]["project_n"] == 1
        assert group["unlabelled_run_ids"] == []


def test_missing_tasks_remain_separate_from_observed_metric_rows(tmp_path):
    path = tmp_path / "result.json"
    value = result(path, "p1", "cfg", 1)
    status = tmp_path / "batch-status.json"
    status.write_text(json.dumps([{"task_id": value["run_id"], "status": "completed"},
                                  {"task_id": "failed-run", "status": "failed", "error_type": "ValueError"}]))
    report = build_report([path], expected_run_ids=[value["run_id"], "failed-run", "absent-run"],
                          batch_status_paths=(status,))
    completion = report["completion"]
    assert completion["checked"] and completion["expected_count"] == 3
    assert len(report["runs"]) == 1 and report["summaries"][0]["runs"] == 1
    missing = {row["run_id"]: row for row in completion["missing_results"]}
    assert missing["failed-run"]["reason"] == "task_failed_before_result"
    assert missing["failed-run"]["error_type"] == "ValueError"
    assert missing["absent-run"]["reason"] == "no_result_file"
    assert build_report([path])["completion"]["checked"] is False


def test_incomparable_wall_proxy_preserves_evidence_but_excludes_time_statistics(tmp_path):
    path = tmp_path / "result.json"
    value = result(path, "p1", "cfg", 2)
    value.update(wall_time_comparable=False, wall_time_source="terminal_audit_mtime_proxy",
                 timing_scope="offline_recovered", initialization_seconds=None)
    path.write_text(json.dumps(value))
    ledger_path = tmp_path / "ledger.json"
    ledger = BudgetLedger(ledger_path, 1)
    ledger.configure_run(value["run_id"], max_usd=0.001, max_calls=1, max_tokens=100, wall_seconds=10)
    report = build_report([path], ledger_paths=(ledger_path,))
    row = report["runs"][0]
    assert row["wall_seconds"] == 2 and row["wall_time_comparable"] is False
    assert row["wall_time_source"] == "terminal_audit_mtime_proxy"
    metrics = report["repeat_variability"][0]["metrics"]
    assert metrics["wall_seconds"]["n"] == 0
    assert metrics["wall_seconds"]["excluded"][0]["reason"] == "incomparable_wall_time"
    assert metrics["actual_usd"]["mean"] == 0
    assert metrics["line_rate"]["mean"] == 0.5
