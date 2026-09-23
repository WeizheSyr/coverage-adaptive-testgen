from copy import deepcopy

import pytest

from adaptive_testgen.evaluation.paired_bounds import evaluate_bounds, universe_hash


def fixture(modules=1, repeats=2, branches=True):
    design = {
        "schema_version": 1,
        "scope": "validation",
        "repeat_ids": list(range(repeats)),
        "modules": [],
        "pairs": [],
    }
    cells, adaptive, native = [], {}, {}
    gate = {
        "fixed_module_denominator": modules,
        "threshold": 0.1,
        "branch_gate": "pass",
        "attribution_gate": "pass",
        "evidence_hashes_verified": True,
        "issues": [],
        "retention": {"requested": 4, "retained": 4},
        "macro_original_alternative_reduction": 0.1,
        "modules": [],
    }
    for i in range(modules):
        file = f"m{i}.py"
        mid = "/sut::" + file
        universe = [{"path": file, "line": 1, "end": None}]
        if branches:
            universe += [{"path": file, "line": 1, "end": 2}, {"path": file, "line": 1, "end": -1}]
        design["modules"].append(
            {
                "module_id": mid,
                "project_root": "/sut",
                "target_file": file,
                "universe_sha256": universe_hash({"universe": universe, "covered": []}),
            }
        )
        gate["modules"].append({"module_id": mid, "decision_contribution": 0.1})
        for repeat in range(repeats):
            pair = {
                "module_id": mid,
                "repeat": repeat,
                "adaptive_run_id": f"a{i}-{repeat}",
                "native_run_id": f"n{i}-{repeat}",
            }
            design["pairs"].append(pair)
            cells.append(
                {
                    **pair,
                    "project_root": "/sut",
                    "target_file": file,
                    "canonical_environment_fingerprint": "env",
                    "source_sha256": "source",
                }
            )
            for arm, results in [("adaptive", adaptive), ("native", native)]:
                coverage = {"universe": universe, "covered": universe if arm == "adaptive" else []}
                execution = {
                    "outcome": "passed",
                    "coverage": coverage,
                    "details": {
                        "measurement_schema": "canonical-source-v2",
                        "source_unchanged": True,
                        "canonical_source_hashes": {file: "source"},
                        "replay": [{"outcome": "passed", "coverage": coverage}] * 2,
                    },
                }
                rid = pair[arm + "_run_id"]
                results[rid] = {
                    "run_id": rid,
                    "config": {
                        "repeat": repeat,
                        "project_root": "/sut",
                        "target_file": file,
                        "strategy": "adaptive" if arm == "adaptive" else "coverup_native",
                    },
                    "fingerprints": {"environment": "env"},
                    "valid": True,
                    "accepted_count": 1,
                    "coverage": coverage,
                    "initial_coverage": {"universe": universe, "covered": []},
                    "final_execution": execution,
                    "native_accepted_test_files": ["test.py"],
                }
    return deepcopy((design, cells, adaptive, native, gate))


def skip(result):
    result["valid"] = False
    e = result["final_execution"]
    e.update(outcome="skipped", passed=0, skipped=1, failed=0, collected=1, returncode=0)
    e["details"]["replay"] = [{"outcome": "skipped", "coverage": e["coverage"]} for _ in range(2)]
    e["details"]["test_report"] = {
        "version": 1,
        "collection_complete": True,
        "collection_issues": [],
        "items": [{"nodeid": "test.py::test_a"}],
        "phases": [
            {"nodeid": "test.py::test_a", "when": when, "outcome": outcome, "xfail": False}
            for when, outcome in [("setup", "passed"), ("call", "skipped"), ("teardown", "passed")]
        ],
    }


def test_exact_positive_and_unknown_is_monotone():
    args = fixture()
    exact = evaluate_bounds(*args)
    assert exact["decision"] == "conservative_directional_pass"
    assert exact["bounds"]["line"]["difference"][0]["fraction"] == [1, 1]
    skip(args[3]["n0-0"])
    bounded = evaluate_bounds(*args)
    assert bounded["decision"] == "conservative_directional_pass"
    assert bounded["bounds"]["branch"]["difference"][0]["fraction"] == [1, 2]
    assert bounded["bounds"]["line"]["difference_pp"] == [50.0, 100.0]
    skip(args[3]["n0-1"])
    assert evaluate_bounds(*args)["decision"] == "not_passed"
    assert evaluate_bounds(*args)["bounds"]["line"]["difference_pp"] == [0.0, 100.0]


def test_exact_zero_is_not_positive():
    args = fixture()
    for n in args[3].values():
        n["coverage"]["covered"] = list(n["coverage"]["universe"])
    assert evaluate_bounds(*args)["decision"] == "not_passed"


def test_invalid_adaptive_blocks_even_with_skip_native():
    args = fixture()
    skip(args[2]["a0-0"])
    skip(args[3]["n0-0"])
    result = evaluate_bounds(*args)
    assert result["decision"] == "evidence_incomplete" and not result["adaptive_all_valid"]
    assert result["bounds"]["line"]["difference"] is None


@pytest.mark.parametrize(
    "mutation", ["missing_replay", "collection", "xfail", "failure", "missing_phase", "count"]
)
def test_skip_classifier_does_not_promote_incomplete_or_nonordinary_skips(mutation):
    args = fixture()
    n = args[3]["n0-0"]
    skip(n)
    e = n["final_execution"]
    report = e["details"]["test_report"]
    if mutation == "missing_replay":
        e["details"]["replay"].pop()
    elif mutation == "collection":
        report["collection_issues"] = ["broken"]
    elif mutation == "xfail":
        report["phases"][1]["xfail"] = True
    elif mutation == "failure":
        report["phases"][1]["outcome"] = "failed"
    elif mutation == "missing_phase":
        report["phases"].pop()
    else:
        e["collected"] = 2
    assert evaluate_bounds(*args)["decision"] == "evidence_incomplete"


def test_skip_setup_is_supported_but_teardown_skip_is_unclassified():
    args = fixture()
    n = args[3]["n0-0"]
    skip(n)
    phases = n["final_execution"]["details"]["test_report"]["phases"]
    phases[0]["outcome"] = "skipped"
    phases.pop(1)
    assert evaluate_bounds(*args)["decision"] == "conservative_directional_pass"
    phases[0]["outcome"] = "passed"
    phases[-1]["outcome"] = "skipped"
    assert evaluate_bounds(*args)["decision"] == "evidence_incomplete"


def test_native_valid_empty_requires_two_no_tests_and_no_inventory():
    args = fixture()
    n = args[3]["n0-0"]
    n["native_accepted_test_files"] = []
    e = n.pop("final_execution")
    e["outcome"] = "no_tests"
    for replay in e["details"]["replay"]:
        replay["outcome"] = "no_tests"
    n["evaluation_provenance"] = {"initial_execution": e}
    assert evaluate_bounds(*args)["decision"] == "conservative_directional_pass"
    e["details"]["replay"].pop()
    assert evaluate_bounds(*args)["decision"] == "evidence_incomplete"


def test_historical_adaptive_empty_exception_is_explicit():
    args = fixture()
    a = args[2]["a0-0"]
    a.update(accepted_count=0, final_execution=None, candidates=[])
    a["coverage"]["covered"] = []
    assert evaluate_bounds(*args)["decision"] == "evidence_incomplete"
    args[0]["historical_adaptive_empty_run_ids"] = ["a0-0"]
    assert evaluate_bounds(*args)["decision"] == "conservative_directional_pass"
    a["candidates"] = [{"accepted": True}]
    with pytest.raises(ValueError, match="historical empty"):
        evaluate_bounds(*args)


def test_missing_native_infrastructure_is_not_unknown_coverage():
    args = fixture()
    args[3]["n0-0"] = {
        "run_id": "n0-0",
        "comparison_unavailable": True,
        "reason": "environment failure",
    }
    assert evaluate_bounds(*args)["decision"] == "evidence_incomplete"


def test_structural_branch_na_cannot_become_coverage_zero():
    result = evaluate_bounds(*fixture(branches=False))
    assert result["bounds"]["branch"]["difference"] is None
    assert result["bounds"]["branch"]["structural_na_module_ids"] == ["/sut::m0.py"]
    assert result["decision"] == "not_passed"


@pytest.mark.parametrize(
    "mutation",
    [
        "missing_cell",
        "extra_result",
        "duplicate_repeat",
        "module_filter",
        "wrong_source",
        "noncanonical",
        "universe",
        "environment",
        "reported",
    ],
)
def test_matrix_and_measurement_tampering_rejected(mutation):
    args = fixture(modules=2)
    if mutation == "missing_cell":
        args[1].pop()
    elif mutation == "extra_result":
        args[3]["extra"] = args[3]["n0-0"]
    elif mutation == "duplicate_repeat":
        args[1][0]["repeat"] = 1
    elif mutation == "module_filter":
        args[0]["modules"].pop()
    elif mutation == "wrong_source":
        args[2]["a0-0"]["final_execution"]["details"]["canonical_source_hashes"]["m0.py"] = (
            "changed"
        )
    elif mutation == "noncanonical":
        args[2]["a0-0"]["final_execution"]["details"]["measurement_schema"] = "raw"
    elif mutation == "universe":
        args[0]["modules"][0]["universe_sha256"] = "0" * 64
    elif mutation == "environment":
        args[2]["a0-0"]["fingerprints"]["environment"] = "other"
    else:
        args[2]["a0-0"]["coverage"] = deepcopy(args[2]["a0-0"]["coverage"])
        args[2]["a0-0"]["coverage"]["covered"] = []
    with pytest.raises(ValueError):
        evaluate_bounds(*args)


@pytest.mark.parametrize("field", ["retention", "attribution", "threshold", "denominator"])
def test_branch_gate_is_not_relaxed(field):
    args = fixture()
    if field == "retention":
        args[4]["retention"]["retained"] = 3
    elif field == "attribution":
        args[4]["attribution_gate"] = "fail"
    elif field == "threshold":
        args[4]["threshold"] = 0.01
    else:
        args[4]["fixed_module_denominator"] = 0
    if field in ("threshold", "denominator"):
        with pytest.raises(ValueError):
            evaluate_bounds(*args)
    else:
        assert evaluate_bounds(*args)["decision"] == "not_passed"


def test_structural_na_preserves_sample_and_mechanism_denominator():
    args = fixture(modules=2)
    file = "m1.py"
    for results in (args[2], args[3]):
        for result in results.values():
            if result["config"]["target_file"] != file:
                continue
            for coverage in (result["coverage"], result["initial_coverage"]):
                coverage["universe"][:] = [t for t in coverage["universe"] if t["end"] is None]
                coverage["covered"][:] = [t for t in coverage["covered"] if t["end"] is None]
    args[0]["modules"][1]["universe_sha256"] = universe_hash(args[2]["a1-0"]["coverage"])
    result = evaluate_bounds(*args)
    assert result["decision"] == "conservative_directional_pass"
    assert result["bounds"]["branch"]["applicable_module_ids"] == ["/sut::m0.py"]
    assert result["bounds"]["branch"]["structural_na_module_ids"] == ["/sut::m1.py"]
    assert len(result["pairs"]) == 4 and result["mechanism"]["macro"]["value"] == 0.1


def test_replay_coordinate_changes_cannot_be_classified_as_native_skip():
    args = fixture()
    n = args[3]["n0-0"]
    skip(n)
    n["final_execution"]["details"]["replay"][0] = deepcopy(
        n["final_execution"]["details"]["replay"][0]
    )
    n["final_execution"]["details"]["replay"][0]["coverage"]["universe"].pop()
    with pytest.raises(ValueError, match="Replay universe"):
        evaluate_bounds(*args)


def test_invalid_native_assertion_is_not_automatically_algorithmic_interval():
    args = fixture()
    n = args[3]["n0-0"]
    skip(n)
    n["final_execution"]["outcome"] = "assertion"
    assert evaluate_bounds(*args)["decision"] == "evidence_incomplete"


def empty_checkpoint_fixture():
    from adaptive_testgen.evaluation.paired_bounds import _hash

    args = fixture()
    args[0]["empty_adaptive_policy"] = "checkpoint_empty_inventory_zero_v1"
    a = args[2]["a0-0"]
    a.update(accepted_count=0, final_execution=None, candidates=[{"accepted": False}])
    a["coverage"]["covered"] = []
    state = {
        "run_id": a["run_id"],
        "config": a["config"],
        "fingerprints": a["fingerprints"],
        "result": a,
        "suite": {},
        "candidates": a["candidates"],
        "coverage": a["coverage"],
        "initial_coverage": a["initial_coverage"],
    }
    args[1][0]["adaptive_empty_inventory_proof"] = {
        "policy": args[0]["empty_adaptive_policy"],
        "checkpoint": {"path": "/proof/checkpoint.json", "sha256": "a" * 64},
        "envelope": {"state": state, "sha256": _hash(state)},
    }
    return args


def test_prospective_empty_checkpoint_is_zero_not_missing_or_fabricated_replay():
    args = empty_checkpoint_fixture()
    result = evaluate_bounds(*args)
    assert result["decision"] == "conservative_directional_pass"
    assert result["pairs"][0]["adaptive_classification"] == "valid_empty_checkpoint"
    assert result["bounds"]["line"]["difference_pp"] == [50.0, 50.0]
    assert args[2]["a0-0"]["final_execution"] is None
    args[0].pop("empty_adaptive_policy")
    assert evaluate_bounds(*args)["decision"] == "evidence_incomplete"


def test_declared_empty_policy_does_not_replace_missing_checkpoint_proof():
    args = empty_checkpoint_fixture()
    args[1][0].pop("adaptive_empty_inventory_proof")
    assert evaluate_bounds(*args)["decision"] == "evidence_incomplete"


@pytest.mark.parametrize(
    "mutation", ["checksum", "suite", "accepted", "initial", "result", "run_id", "reference"]
)
def test_empty_checkpoint_tampering_cannot_become_zero(mutation):
    from adaptive_testgen.evaluation.paired_bounds import _hash

    args = empty_checkpoint_fixture()
    proof = args[1][0]["adaptive_empty_inventory_proof"]
    state = proof["envelope"]["state"]
    if mutation == "checksum":
        proof["envelope"]["sha256"] = "0" * 64
    elif mutation == "suite":
        state["suite"] = {"test.py": "def test_x(): assert True"}
    elif mutation == "accepted":
        state["candidates"] = [{"accepted": True}]
    elif mutation == "initial":
        state["initial_coverage"] = {"universe": [], "covered": []}
    elif mutation == "result":
        state["result"] = deepcopy(state["result"])
        state["result"]["valid"] = False
    elif mutation == "run_id":
        state["run_id"] = "another"
    else:
        proof["checkpoint"].pop("sha256")
    if mutation != "checksum":
        proof["envelope"]["sha256"] = _hash(state)
    with pytest.raises(ValueError):
        evaluate_bounds(*args)


def test_exact_branch_boundary_does_not_fail_due_to_float_rounding():
    args = fixture(modules=3)
    # 1/7 + 11/70 + 0 == 3/10 exactly; decimal float spellings sum below it.
    for row, exact in zip(args[4]["modules"], ([1, 7], [11, 70], [0, 1]), strict=True):
        row["decision_contribution_fraction"] = exact
        row["decision_contribution"] = exact[0] / exact[1]
    args[4]["macro_fraction"] = [1, 10]
    result = evaluate_bounds(*args)
    assert result["decision"] == "conservative_directional_pass"
    assert result["mechanism"]["macro"]["fraction"] == [1, 10]
    args[4]["macro_fraction"] = [1, 9]
    with pytest.raises(ValueError, match="macro exact"):
        evaluate_bounds(*args)


def test_historical_branch_counts_supply_exact_fraction_and_reject_inconsistent_display():
    args = fixture()
    args[4]["modules"][0]["postgain_context_instance"] = {
        "before_alternatives": 10,
        "deleted_alternatives": 1,
    }
    assert evaluate_bounds(*args)["mechanism"]["macro"]["fraction"] == [1, 10]
    args[4]["modules"][0]["decision_contribution"] = 0.2
    with pytest.raises(ValueError, match="float/exact"):
        evaluate_bounds(*args)
