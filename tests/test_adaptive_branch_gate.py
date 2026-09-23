from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


G = load("adaptive_branch_gate", ROOT / "scripts/evaluate-adaptive-branch-gates.py")
FIX = load("old_branch_fixtures", ROOT / "tests/test_branch_elimination_gates.py")


def fixture():
    from adaptive_testgen.evaluation.paired_bounds import universe_hash

    plans, decomposition, _ = FIX.fixture()
    plans = [c for c in plans if c["strategy"] == "adaptive"]
    decomposition["contexts"] = [
        r for r in decomposition["contexts"] if r["strategy"] == "adaptive"
    ]
    decomposition["requests"] = [
        r for r in decomposition["requests"] if r["strategy"] == "adaptive"
    ]
    design = dict(
        schema_version=1, scope="development", repeat_ids=list(range(5)), modules=[], pairs=[]
    )
    results, counts = {}, {}
    for c in plans:
        rid = G.OLD.digest(c)[:24]
        row = next(r for r in decomposition["contexts"] if r["run_id"] == rid)
        coverage = {"universe": row["branch_size"]["original"]["branch_targets"], "covered": []}
        module = {
            "module_id": G.OLD.key(c),
            "project_root": c["project_root"],
            "target_file": c["target_file"],
            "universe_sha256": universe_hash(coverage),
        }
        if module not in design["modules"]:
            design["modules"].append(module)
        design["pairs"].append(
            dict(
                module_id=G.OLD.key(c),
                repeat=c["repeat"],
                adaptive_run_id=rid,
                native_run_id="native-" + rid,
            )
        )
        results[rid] = dict(run_id=rid, config=c, initial_coverage=coverage, coverage=coverage)
        counts[rid] = 2
    return design, plans, decomposition, results, counts


def test_adaptive_only_boundary_no_fabricated_full_or_coverage_gate():
    result = G.evaluate(*fixture())
    assert result["decision"] == "pass" and result["planned_runs"] == 30
    assert result["macro_fraction"] == [1, 10]
    assert result["retention"] == {"contexts": 60, "requested": 60, "retained": 60}
    assert "coverage_gate" not in result


def test_fixed_subset_design_supports_new_three_module_validation():
    args = list(fixture())
    keep = {m["module_id"] for m in args[0]["modules"][:3]}
    args[0]["scope"] = "validation"
    args[0]["modules"] = args[0]["modules"][:3]
    args[0]["pairs"] = [p for p in args[0]["pairs"] if p["module_id"] in keep]
    args[1] = [c for c in args[1] if G.OLD.key(c) in keep]
    ids = {G.OLD.digest(c)[:24] for c in args[1]}
    for name in ("contexts", "requests"):
        args[2][name] = [r for r in args[2][name] if r["run_id"] in ids]
    for index in (3, 4):
        args[index] = {k: v for k, v in args[index].items() if k in ids}
    result = G.evaluate(*args)
    assert (
        result["planned_runs"] == 15
        and result["fixed_module_denominator"] == 3
        and result["decision"] == "pass"
    )


def test_no_opportunity_keeps_fixed_denominator():
    args = fixture()
    module = args[0]["modules"][0]["module_id"]
    for row in args[2]["contexts"] + args[2]["requests"]:
        if row["module_id"] == module:
            row["phase"] = "initial"
    result = G.evaluate(*args)
    assert result["macro_fraction"] == [1, 12] and result["decision"] == "fail"
    assert result["modules"][0]["status"] == "no_postgain_opportunity"


@pytest.mark.parametrize(
    "field",
    [
        "universe",
        "missing_result",
        "missing_pair",
        "duplicate_context",
        "request_weight",
        "wrong_strategy",
    ],
)
def test_invalid_matrix_or_evidence_rejected(field):
    args = fixture()
    if field == "universe":
        args[0]["modules"][0]["universe_sha256"] = "0" * 64
    elif field == "missing_result":
        args[3].pop(next(iter(args[3])))
    elif field == "missing_pair":
        args[0]["pairs"].pop()
    elif field == "duplicate_context":
        args[2]["contexts"].append(args[2]["contexts"][0])
    elif field == "request_weight":
        args[2]["contexts"][0]["active_request_count"] = 0
    else:
        args[2]["contexts"][0]["strategy"] = "full"
    with pytest.raises(ValueError):
        G.evaluate(*args)


@pytest.mark.parametrize("field", ["retention", "mapping", "ledger_calls", "skipped_attribution"])
def test_real_failures_prevent_gate_success(field):
    args = fixture()
    row = args[2]["contexts"][0]
    if field == "retention":
        row["branch_size"]["requested_retention"]["retained_count"] = 0
        row["branch_size"]["requested_retention"]["branches"][0]["status"] = "lost"
    elif field == "mapping":
        row["branch_size"]["ambiguities"] = ["unresolved"]
    elif field == "ledger_calls":
        args[4][row["run_id"]] += 1
    else:
        args[2]["skipped"].append({"reason": "unknown_request_context"})
    result = G.evaluate(*args)
    assert result["decision"] == "fail" and result["attribution_gate"] == "fail"


def test_structural_zero_branch_module_contributes_zero_without_shrinking_design():
    from adaptive_testgen.evaluation.paired_bounds import universe_hash

    args = fixture()
    module = args[0]["modules"][0]
    ids = {p["adaptive_run_id"] for p in args[0]["pairs"] if p["module_id"] == module["module_id"]}
    line = {"path": "subject.py", "line": 1, "end": None}
    coverage = {"universe": [line], "covered": []}
    module["universe_sha256"] = universe_hash(coverage)
    for rid in ids:
        args[3][rid]["initial_coverage"] = coverage
        args[3][rid]["coverage"] = coverage
    for row in args[2]["contexts"]:
        if row["run_id"] not in ids:
            continue
        branch = row["branch_size"]
        for key in ("original", "source_and_anchors"):
            branch[key] = dict(decisions=0, alternatives=0, decision_sites=[], branch_targets=[])
        branch["requested_retention"] = dict(total=0, retained_count=0, branches=[])
    result = G.evaluate(*args)
    assert result["fixed_module_denominator"] == 6
    assert result["modules"][0]["status"] == "structural_na"
    assert result["macro_fraction"] == [1, 12] and result["decision"] == "fail"


def test_raw_request_must_bind_both_ledger_run_and_filename():
    records = {"request": {"run_id": "actual"}}
    G.validate_api_binding(
        Path("request.json"), {"request_id": "request", "run_id": "actual"}, records
    )
    with pytest.raises(ValueError, match="run identity"):
        G.validate_api_binding(
            Path("request.json"), {"request_id": "request", "run_id": "other"}, records
        )
    with pytest.raises(ValueError, match="filename"):
        G.validate_api_binding(
            Path("renamed.json"), {"request_id": "request", "run_id": "actual"}, records
        )


def test_final_evidence_recheck_detects_late_change(tmp_path):
    path = tmp_path / "evidence.json"
    path.write_text("{}")
    hashes = {str(path): G.OLD.file_hash(path)}
    G.OLD.verify_hashes(hashes)
    path.write_text('{"changed": true}')
    with pytest.raises(ValueError, match="Stale evidence"):
        G.OLD.verify_hashes(hashes)
