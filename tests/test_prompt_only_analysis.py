import importlib.util
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest

from adaptive_testgen.evaluation.paired_bounds import universe_hash
from adaptive_testgen.schema import stable_hash

SPEC = importlib.util.spec_from_file_location(
    "prompt_only_analysis", Path(__file__).parents[1] / "scripts/analyze-prompt-only-ablation.py"
)
assert SPEC and SPEC.loader
G = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(G)
SOURCE = "def f(x):\n    if x:\n        return 1\n    return 0\n\ndef g(y):\n    if y:\n        return 2\n    return 0\n"


def metric_state(policy="reconstruct", support=False):
    lines = SOURCE.splitlines()
    universe = [{"path": "m.py", "line": 2, "end": end} for end in (3, 4)] + [
        {"path": "m.py", "line": 7, "end": end} for end in (8, 9)
    ]
    all_lines = list(range(1, len(lines) + 1)) if policy == "prompt_only" else list(range(1, 5))
    view = {
        "text": SOURCE if policy == "prompt_only" else "\n".join(lines[:4]) + "\n",
        "strategy": "adaptive",
        "retained_lines": all_lines,
        "source_hash": sha256(SOURCE.encode()).hexdigest(),
        "metadata": {
            "source_scope": "module" if policy == "prompt_only" else "callable",
            "line_map": all_lines,
            "support_context": "\n".join(lines[5:]) if support else "",
            "support_line_map": list(range(6, 10)) if support else [],
        },
    }
    saved = {
        "view": view,
        "source_scope": "module" if policy == "prompt_only" else "callable",
        "active_target": {"qualname": "f"},
        "requested_targets": [universe[0]],
        "coverage_snapshot": {"universe": universe, "covered": []},
        "target_anchors": {},
    }
    return {
        "config": {"target_file": "m.py", "source_presentation": policy},
        "contexts": [saved],
        "initial_coverage": saved["coverage_snapshot"],
    }


def test_common_module_and_focus_denominators_distinguish_scope_from_pruning():
    scoped = G.source_metrics(SOURCE, metric_state(), 0)
    full = G.source_metrics(SOURCE, metric_state("prompt_only"), 0)
    assert (
        scoped["full_module"]["original"]["alternatives"]
        == full["full_module"]["original"]["alternatives"]
        == 4
    )
    assert scoped["full_module_removed_alternatives"] == 2
    assert scoped["within_focus_removed_alternatives"] == 0
    assert scoped["outside_focus_removed_alternatives"] == 2
    assert full["full_module_removed_alternatives"] == 0


def test_shared_support_restoration_is_deduplicated_and_visible():
    result = G.source_metrics(SOURCE, metric_state(support=True), 0)
    assert result["support_restored_alternatives"] == 2
    assert result["full_module_with_shared_support"]["source_and_anchors"]["alternatives"] == 4
    result = G.source_metrics(SOURCE, metric_state("prompt_only", support=True), 0)
    assert result["support_restored_alternatives"] == 0
    assert result["full_module_with_shared_support"]["source_and_anchors"]["alternatives"] == 4


def test_prompt_only_exact_bytes_and_support_coordinates_required():
    state = metric_state("prompt_only")
    state["contexts"][0]["view"]["text"] = SOURCE.rstrip()
    with pytest.raises(ValueError, match="exact original"):
        G.source_metrics(SOURCE, state, 0)
    state = metric_state(support=True)
    state["contexts"][0]["view"]["metadata"]["support_line_map"][0] = 1
    with pytest.raises(ValueError, match="Support differs"):
        G.source_metrics(SOURCE, state, 0)


def fixture():
    universe = [
        {"path": "m.py", "line": 1, "end": None},
        {"path": "m.py", "line": 2, "end": 3},
        {"path": "m.py", "line": 2, "end": 4},
    ]
    module = {
        "module_id": "/sut::m.py",
        "project_root": "/sut",
        "target_file": "m.py",
        "universe_sha256": universe_hash({"universe": universe, "covered": []}),
    }
    design = {"schema_version": 1, "modules": [module], "repeat_ids": [0], "pairs": []}
    results = {}
    states = {}
    pair = {"module_id": module["module_id"], "repeat": 0}
    for arm in G.ARMS:
        config = {
            "project_root": "/sut",
            "target_file": "m.py",
            "qualname": None,
            "repeat": 0,
            "strategy": "adaptive",
            "support_policy": "shared_full",
            "source_presentation": arm,
        }
        rid = stable_hash(config)[:24]
        pair[arm + "_run_id"] = rid
        coverage = {"universe": universe, "covered": universe if arm == "reconstruct" else []}
        execution = {
            "outcome": "passed",
            "coverage": coverage,
            "details": {
                "measurement_schema": "canonical-source-v2",
                "source_unchanged": True,
                "canonical_source_hashes": {"m.py": sha256(SOURCE.encode()).hexdigest()},
                "replay": [{"outcome": "passed", "coverage": coverage}] * 2,
            },
        }
        result = {
            "run_id": rid,
            "config": config,
            "fingerprints": {
                "config": stable_hash(config),
                "environment": "env",
                "project": {"m.py": sha256(SOURCE.encode()).hexdigest()},
                "generator": {"commit": "same"},
            },
            "coverage": coverage,
            "initial_coverage": {"universe": universe, "covered": []},
            "valid": True,
            "accepted_count": 1,
            "final_execution": execution,
            "candidates": [{"round": 0, "accepted": True, "coverage_after": coverage}],
            "stop_reason": "stagnation",
            "contexts": [],
        }
        state = {
            "result": result,
            "run_id": rid,
            "config": config,
            "fingerprints": result["fingerprints"],
            "initial_coverage": result["initial_coverage"],
            "coverage": coverage,
            "contexts": [],
            "candidates": result["candidates"],
            "suite": {"test.py": "pass"},
        }
        states[rid] = {"state": state, "sha256": stable_hash(state)}
        results[rid] = result
    design["pairs"] = [pair]
    return (
        design,
        results,
        states,
        {"requests": {}},
        {"requests": []},
        {},
        {module["module_id"]: SOURCE},
    )


def test_strict_paired_endpoint_difference_no_invented_acceptance_gate():
    result = G.evaluate(*fixture())
    assert result["coverage"]["line"]["difference_pp"] == 100
    assert result["coverage"]["branch"]["difference_pp"] == 100
    assert "decision" not in result


def test_invalid_endpoint_is_na_not_zero_or_success_only_mean():
    args = fixture()
    rid = args[0]["pairs"][0]["prompt_only_run_id"]
    args[1][rid]["valid"] = False
    args[1][rid]["final_execution"]["outcome"] = "unstable"
    args[2][rid]["sha256"] = stable_hash(args[2][rid]["state"])
    result = G.evaluate(*args)
    assert result["coverage"]["line"]["difference_pp"] is None
    assert result["pairs"][0]["line"]["status"] == "invalid_na"


@pytest.mark.parametrize("mutation", ["config", "missing", "checksum"])
def test_matrix_or_config_changes_rejected(mutation):
    args = fixture()
    rid = args[0]["pairs"][0]["prompt_only_run_id"]
    if mutation == "config":
        args[1][rid]["config"]["history"] = "retain"
    elif mutation == "missing":
        args[1].pop(rid)
    else:
        args[2][rid]["sha256"] = "bad"
    with pytest.raises(ValueError):
        G.evaluate(*args)


def test_unknown_inputs_preserve_bounds_and_overall_calls():
    known = {
        "request_id": "a",
        "status": "completed",
        "usage": {"input_tokens": 10, "output_tokens": 3},
        "actual_usd": 0.01,
    }
    unknown = {"request_id": "b", "status": "unknown", "reserved_usd": 0.02}
    raw = {"b": {"request": {"input": [], "max_output_tokens": 2048}}}
    usage = G._usage([known, unknown], raw)
    assert usage["calls"] == 2 and usage["input_token_interval"][0] == 10
    assert usage["input_token_interval"][1] > 522 and usage["unknown_reserved_usd"] == 0.02


def test_report_optin_variant_preserves_default_protocol_and_variant():
    from adaptive_testgen.evaluation.report import _row

    args = fixture()
    a, b = [deepcopy(args[1][args[0]["pairs"][0][arm + "_run_id"]]) for arm in G.ARMS]
    for r in (a, b):
        r["schema_version"] = 1
        r["wall_seconds"] = 0
        r["candidates"] = []
        r["accepted_count"] = 0
        r["coverage"]["covered"] = []
        r["final_execution"] = None
    a["config"].pop("source_presentation")
    a["fingerprints"]["config"] = stable_hash(a["config"])
    # _row reads the source artifact hash, so use this test file as stable existing path.
    ar = _row(a, Path(__file__), {})
    br = _row(b, Path(__file__), {})
    assert "source_presentation" not in ar["variant"]
    assert br["variant"]["source_presentation"] == "prompt_only"
    assert ar["variant_id"] != br["variant_id"] and ar["protocol_id"] == br["protocol_id"]


def test_actual_sent_context_usage_stages_and_scope_metrics_join_exactly():
    args = fixture()
    for pair in args[0]["pairs"]:
        for arm in G.ARMS:
            rid = pair[arm + "_run_id"]
            state = args[2][rid]["state"]
            source_state = metric_state("prompt_only" if arm == "prompt_only" else "reconstruct")
            saved = source_state["contexts"][0]
            saved["active_target"] = {"qualname": None}
            saved["dependencies"] = {"mode": "prefetch", "records": [], "missing": []}
            saved["coverage_snapshot"] = state["initial_coverage"]
            saved["requested_targets"] = state["initial_coverage"]["universe"]
            state["contexts"] = [saved]
            state["candidates"][:] = [
                {"round": 0, "accepted": False, "coverage_after": state["initial_coverage"]},
                {"round": 1, "accepted": True, "coverage_after": state["coverage"]},
            ]
            content = G.reconstruct(state)[0]["content"]
            request_id = arm + "-request"
            args[3]["requests"][request_id] = {
                "run_id": rid,
                "status": "completed",
                "usage": {
                    "input_tokens": 20,
                    "output_tokens": 2,
                    "cached_tokens": 0,
                    "cache_write_tokens": 0,
                    "reasoning_tokens": 0,
                },
                "actual_usd": 0.000003,
            }
            args[4]["requests"].append(
                {
                    "request_id": request_id,
                    "run_id": rid,
                    "match_status": "exact_unique",
                    "active_context_index": 0,
                }
            )
            args[5][request_id] = {
                "request_id": request_id,
                "run_id": rid,
                "status": "completed",
                "usage": args[3]["requests"][request_id]["usage"],
                "response": {"usage": {"input_tokens": 20, "output_tokens": 2}},
                "request": {
                    "model": "gpt-6-luna",
                    "reasoning": {"effort": "none"},
                    "max_output_tokens": 2048,
                    "temperature": 0,
                    "input": [{"role": "user", "content": content}],
                },
            }
            second_id = request_id + "-repair"
            args[3]["requests"][second_id] = deepcopy(args[3]["requests"][request_id])
            args[4]["requests"].append(
                {
                    "request_id": second_id,
                    "run_id": rid,
                    "match_status": "exact_unique",
                    "active_context_index": 0,
                }
            )
            args[5][second_id] = deepcopy(args[5][request_id])
            args[5][second_id]["request_id"] = second_id
            args[5][second_id]["request"]["input"].append(
                {"role": "user", "content": "Previous candidate failed; repair it."}
            )
            args[2][rid]["sha256"] = stable_hash(state)
    args[3]["prices"] = {
        "input_per_million": 0.1,
        "output_per_million": 0.5,
        "cached_per_million": 0.01,
        "cache_write_per_million": 0.125,
    }
    result = G.evaluate(*args)
    assert len(result["sent_source_metrics"]) == 2
    assert result["usage_totals"]["prompt_only"]["calls"] == 2
    assert result["usage_totals"]["reconstruct"]["input_token_interval"] == [40, 40]
    for run in result["usage_by_run"].values():
        assert (
            run["through_first_gain_context_proxy"]["calls"] == 2
            and run["terminal_stagnation_context_proxy"]["calls"] == 0
        )
    request = next(iter(args[5].values()))
    request["request"]["input"][0]["content"] = "another context"
    with pytest.raises(ValueError, match="prompt absent"):
        G.evaluate(*args)


def test_raw_usage_model_and_cost_crosschecks_reject_inconsistent_evidence():
    usage = {
        "input_tokens": 20,
        "output_tokens": 2,
        "cached_tokens": 0,
        "cache_write_tokens": 0,
        "reasoning_tokens": 0,
    }
    record = {"status": "completed", "usage": usage, "actual_usd": 0.000003}
    audit = {
        "status": "completed",
        "usage": usage,
        "response": {"usage": {"input_tokens": 20, "output_tokens": 2}},
        "request": {
            "model": "gpt-6-luna",
            "reasoning": {"effort": "none"},
            "max_output_tokens": 2048,
            "temperature": 0,
        },
    }
    prices = {
        "input_per_million": 0.1,
        "output_per_million": 0.5,
        "cached_per_million": 0.01,
        "cache_write_per_million": 0.125,
    }
    G.validate_account(audit, record, prices)
    changed = deepcopy(record)
    changed["usage"]["input_tokens"] = 999
    with pytest.raises(ValueError, match="usage differs"):
        G.validate_account(audit, changed, prices)
    changed = deepcopy(audit)
    changed["request"]["model"] = "another"
    with pytest.raises(ValueError, match="model/output"):
        G.validate_account(changed, record, prices)
    changed = deepcopy(record)
    changed["actual_usd"] = 0.01
    with pytest.raises(ValueError, match="dollar/usage"):
        G.validate_account(audit, changed, prices)
