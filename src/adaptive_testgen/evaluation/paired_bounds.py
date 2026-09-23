"""Pure, fixed-design conservative coverage bounds; no execution or artifact mutation.

The caller verifies immutable references, generator provenance and budget evidence.
This layer independently checks endpoint identity and canonical measurement evidence.
Intervals complete undefined native endpoints; they are not confidence intervals.
"""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from typing import Any


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _hash(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _targets(coverage: dict[str, Any]) -> tuple[set[str], set[str]]:
    sets = []
    for key in ("universe", "covered"):
        values = coverage[key]
        _require(isinstance(values, list), "Malformed target list")
        for target in values:
            _require(
                set(target) == {"path", "line", "end"}
                and isinstance(target["path"], str)
                and type(target["line"]) is int
                and (target["end"] is None or type(target["end"]) is int),
                "Malformed target coordinates",
            )
        normalized = {json.dumps(t, sort_keys=True) for t in values}
        _require(len(normalized) == len(values), "Duplicate coverage coordinates")
        sets.append(normalized)
    _require(sets[1] <= sets[0], "Covered coordinates outside original universe")
    return sets[0], sets[1]


def universe_hash(coverage: dict[str, Any]) -> str:
    """Same canonical universe digest as the historical comparison loader."""
    _targets(coverage)
    return _hash(sorted(coverage["universe"], key=lambda t: json.dumps(t, sort_keys=True)))


def _canonical(execution: dict[str, Any], cell: dict[str, Any], universe: set[str]) -> None:
    details = execution.get("details", {})
    _require(
        details.get("measurement_schema") == "canonical-source-v2"
        and details.get("source_unchanged") is True,
        "Noncanonical or changed-source measurement",
    )
    _require(
        details.get("canonical_source_hashes", {}).get(cell["target_file"])
        == cell["source_sha256"],
        "Canonical source identity mismatch",
    )
    _require(_targets(execution["coverage"])[0] == universe, "Measured universe mismatch")


def _skip_report(execution: dict[str, Any]) -> bool:
    """Only ordinary pytest skip, with complete final structured node evidence.

    Runner stores per-node phases for the final replay only. The other replay is
    attested by its outcome/coverage summary, not an invented per-node trace.
    """
    report = execution.get("details", {}).get("test_report", {})
    if (
        report.get("version") != 1
        or report.get("collection_complete") is not True
        or report.get("collection_issues") != []
        or execution.get("failed") != 0
        or execution.get("returncode") != 0
    ):
        return False
    items, phases = report.get("items"), report.get("phases")
    if not isinstance(items, list) or not isinstance(phases, list) or not items:
        return False
    ids = [x.get("nodeid") for x in items]
    if any(not isinstance(x, str) or not x for x in ids) or len(set(ids)) != len(ids):
        return False
    by_node: dict[str, dict[str, str]] = {x: {} for x in ids}
    for phase in phases:
        node, when, outcome = phase.get("nodeid"), phase.get("when"), phase.get("outcome")
        if (
            node not in by_node
            or when not in {"setup", "call", "teardown"}
            or outcome not in {"passed", "skipped"}
            or phase.get("xfail") is not False
            or when in by_node[node]
        ):
            return False
        by_node[node][when] = outcome
    skipped = passed = 0
    for events in by_node.values():
        if events == {"setup": "passed", "call": "passed", "teardown": "passed"}:
            passed += 1
        elif events in (
            {"setup": "skipped", "teardown": "passed"},
            {"setup": "passed", "call": "skipped", "teardown": "passed"},
        ):
            skipped += 1
        else:
            return False
    return (
        skipped > 0
        and execution.get("skipped") == skipped
        and execution.get("passed") == passed
        and execution.get("collected") == len(ids)
    )


EMPTY_POLICY = "checkpoint_empty_inventory_zero_v1"


def _checkpoint_empty(result: dict[str, Any], cell: dict[str, Any]) -> bool:
    proof = cell.get("adaptive_empty_inventory_proof")
    if proof is None:
        return False
    _require(
        isinstance(proof, dict) and proof.get("policy") == EMPTY_POLICY,
        "Wrong adaptive empty proof policy",
    )
    reference = proof.get("checkpoint", {})
    _require(
        isinstance(reference.get("path"), str)
        and bool(reference["path"])
        and isinstance(reference.get("sha256"), str)
        and len(reference["sha256"]) == 64,
        "Missing hash-bound empty checkpoint reference",
    )
    envelope = proof.get("envelope", {})
    state = envelope.get("state")
    _require(
        isinstance(state, dict) and envelope.get("sha256") == _hash(state),
        "Invalid empty checkpoint checksum",
    )
    _require(
        state.get("run_id") == result["run_id"]
        and state.get("result") == result
        and state.get("config") == result["config"]
        and state.get("fingerprints") == result["fingerprints"],
        "Empty checkpoint/result identity mismatch",
    )
    candidates = result.get("candidates")
    _require(
        isinstance(candidates, list)
        and state.get("candidates") == candidates
        and not any(c.get("accepted") for c in candidates)
        and state.get("suite") == {}
        and not result["config"].get("initial_tests")
        and result.get("accepted_count") == 0
        and result.get("valid") is True
        and result.get("final_execution") is None
        and state.get("coverage") == state.get("initial_coverage") == result["coverage"]
        and result["coverage"] == result["initial_coverage"]
        and not result["coverage"]["covered"],
        "Contradictory adaptive empty inventory proof",
    )
    return True


def _classify(
    result: dict[str, Any],
    arm: str,
    cell: dict[str, Any],
    module: dict[str, Any],
    historical_empty: set[str],
    empty_policy: str | None,
) -> str:
    _require(result.get("run_id") == cell[f"{arm}_run_id"], "Endpoint run identity mismatch")
    if result.get("comparison_unavailable") is True:
        return "evidence_incomplete"
    config = result["config"]
    _require(
        config.get("repeat") == cell["repeat"]
        and config.get("project_root") == module["project_root"]
        and config.get("target_file") == module["target_file"]
        and config.get("strategy") == ("adaptive" if arm == "adaptive" else "coverup_native"),
        "Endpoint configuration mismatch",
    )
    _require(type(result.get("valid")) is bool, "Untyped endpoint validity")
    _require(
        result["fingerprints"]["environment"] == cell["canonical_environment_fingerprint"],
        "Endpoint environment mismatch",
    )
    coverage = result["coverage"]
    universe, covered = _targets(coverage)
    _require(universe_hash(coverage) == module["universe_sha256"], "Preflight universe mismatch")
    _require(_targets(result["initial_coverage"])[0] == universe, "Initial universe mismatch")
    empty = (
        result.get("native_accepted_test_files") == []
        if arm == "native"
        else result.get("accepted_count") == 0
    )
    execution = result.get("final_execution")
    if result["valid"] and empty:
        _require(not covered, "Valid empty endpoint has nonzero coverage")
        if arm == "native":
            execution = result.get("evaluation_provenance", {}).get("initial_execution")
        elif execution is None and result["run_id"] in historical_empty:
            _require(
                not any(c.get("accepted") for c in result.get("candidates", []))
                and not config.get("initial_tests")
                and coverage == result["initial_coverage"],
                "Contradictory historical empty proof",
            )
            return "valid_empty_historical"
        elif execution is None and empty_policy == EMPTY_POLICY:
            return (
                "valid_empty_checkpoint"
                if _checkpoint_empty(result, cell)
                else "evidence_incomplete"
            )
    if not isinstance(execution, dict):
        return "evidence_incomplete"
    _canonical(execution, cell, universe)
    replays = execution["details"].get("replay")
    if not isinstance(replays, list) or len(replays) != 2:
        return "evidence_incomplete"
    for replay in replays:
        _require(
            isinstance(replay, dict) and isinstance(replay.get("outcome"), str),
            "Malformed replay summary",
        )
        _require(_targets(replay["coverage"])[0] == universe, "Replay universe mismatch")
    if result["valid"]:
        expected = "no_tests" if empty else "passed"
        _require(execution["coverage"] == coverage, "Reported/final coverage mismatch")
        _require(
            execution["outcome"] == expected
            and all(x["outcome"] == expected and x["coverage"] == coverage for x in replays),
            "Valid endpoint contradicts stable replay evidence",
        )
        return "valid_empty" if empty else "valid"
    if arm == "adaptive":
        return "invalid_adaptive"
    if (
        execution["outcome"] == "skipped"
        and all(
            x["outcome"] == "skipped" and x["coverage"] == execution["coverage"] for x in replays
        )
        and _skip_report(execution)
    ):
        return "algorithmic_invalid_skip"
    return "unclassified_invalid_native"


def _fraction(value: Fraction) -> dict[str, Any]:
    return {"fraction": [value.numerator, value.denominator], "value": float(value)}


def _mechanism(gate: dict[str, Any], module_ids: set[str]) -> dict[str, Any]:
    rows = gate.get("modules", [])
    _require(
        len(rows) == len(module_ids) and {r["module_id"] for r in rows} == module_ids,
        "Branch mechanism module denominator mismatch",
    )
    _require(
        gate.get("fixed_module_denominator") == len(module_ids) and gate.get("threshold") == 0.1,
        "Branch mechanism definition/threshold mismatch",
    )

    def exact_pair(value: Any) -> Fraction:
        _require(
            isinstance(value, list)
            and len(value) == 2
            and all(type(x) is int for x in value)
            and value[1] > 0,
            "Malformed exact branch fraction",
        )
        return Fraction(value[0], value[1])

    values = []
    for row in rows:
        if "decision_contribution_fraction" in row:
            value = exact_pair(row["decision_contribution_fraction"])
        elif "postgain_context_instance" in row:
            counts = row["postgain_context_instance"]
            before, deleted = counts["before_alternatives"], counts["deleted_alternatives"]
            _require(
                type(before) is int and type(deleted) is int and 0 <= deleted <= before,
                "Invalid original branch counts",
            )
            value = Fraction(deleted, before) if before else Fraction()
        else:
            value = Fraction(str(row["decision_contribution"]))
        _require(
            abs(float(value) - row["decision_contribution"]) < 1e-12,
            "Branch contribution float/exact mismatch",
        )
        values.append(value)
    _require(all(0 <= v <= 1 for v in values), "Invalid branch mechanism contribution")
    macro = sum(values, Fraction()) / len(values)
    _require(
        abs(float(macro) - gate["macro_original_alternative_reduction"]) < 1e-12,
        "Branch mechanism aggregate mismatch",
    )
    if "macro_fraction" in gate:
        _require(
            exact_pair(gate["macro_fraction"]) == macro, "Branch macro exact fraction mismatch"
        )
    retention = gate.get("retention", {})
    passed = (
        gate.get("branch_gate") == "pass"
        and gate.get("attribution_gate") == "pass"
        and gate.get("evidence_hashes_verified") is True
        and not gate.get("issues")
        and type(retention.get("requested")) is int
        and retention["requested"] >= 0
        and retention["requested"] == retention.get("retained")
        and macro >= Fraction(1, 10)
    )
    return {"passed": passed, "macro": _fraction(macro), "retention": retention}


def evaluate_bounds(
    design: dict[str, Any],
    cells: list[dict[str, Any]],
    adaptive: dict[str, Any],
    native: dict[str, Any],
    branch_gate: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate a fixed prospective design; malformed identities raise ValueError.

    Missing measurement evidence yields ``evidence_incomplete``; it is never an
    algorithmic-invalid interval. Artifact/provenance hashes are verified by CLI.
    """
    _require(
        design.get("schema_version") == 1
        and design.get("scope") in {"development", "validation", "formal"},
        "Unknown design",
    )
    modules = design["modules"]
    module_ids = {m["module_id"] for m in modules}
    repeats = design["repeat_ids"]
    _require(bool(modules) and len(module_ids) == len(modules), "Duplicate/empty module design")
    _require(
        bool(repeats)
        and all(type(x) is int for x in repeats)
        and len(set(repeats)) == len(repeats),
        "Duplicate/empty repeat design",
    )
    for module in modules:
        _require(
            module["module_id"] == module["project_root"] + "::" + module["target_file"],
            "Module identity mismatch",
        )
        _require(
            isinstance(module["universe_sha256"], str) and len(module["universe_sha256"]) == 64,
            "Missing preflight universe hash",
        )
    keys = ("module_id", "repeat", "adaptive_run_id", "native_run_id")
    planned = {tuple(c[k] for k in keys) for c in design["pairs"]}
    observed = {tuple(c[k] for k in keys) for c in cells}
    expected = {(m, r) for m in module_ids for r in repeats}
    _require(
        len(planned) == len(design["pairs"]) == len(cells) == len(observed)
        and planned == observed
        and {(c[0], c[1]) for c in planned} == expected
        and len(planned) == len(expected),
        "Missing/extra/duplicate fixed matrix cells",
    )
    for arm, results in (("adaptive", adaptive), ("native", native)):
        ids = {c[f"{arm}_run_id"] for c in cells}
        _require(
            len(ids) == len(cells) and set(results) == ids, "Missing/extra/duplicate result IDs"
        )
    _require(not set(adaptive) & set(native), "Cross-arm run identity collision")
    historical_empty = set(design.get("historical_adaptive_empty_run_ids", []))
    _require(historical_empty <= set(adaptive), "Unknown historical empty exception ID")
    empty_policy = design.get("empty_adaptive_policy")
    _require(empty_policy in (None, EMPTY_POLICY), "Unknown adaptive empty policy")
    mechanism = _mechanism(branch_gate, module_ids)
    pairs = []
    classifications = []
    values: dict[tuple[str, str], list[tuple[Fraction, Fraction] | None]] = {}
    denominators: dict[tuple[str, str], int] = {}
    complete = all_valid = True
    for cell in cells:
        module = next(m for m in modules if m["module_id"] == cell["module_id"])
        _require(
            cell["project_root"] == module["project_root"]
            and cell["target_file"] == module["target_file"],
            "Cell source mismatch",
        )
        a, n = adaptive[cell["adaptive_run_id"]], native[cell["native_run_id"]]
        ac = _classify(a, "adaptive", cell, module, historical_empty, empty_policy)
        nc = _classify(n, "native", cell, module, historical_empty, empty_policy)
        av = ac.startswith("valid")
        eligible = av and (nc.startswith("valid") or nc == "algorithmic_invalid_skip")
        all_valid &= av
        complete &= eligible
        row = {k: cell[k] for k in keys}
        row.update(adaptive_classification=ac, native_classification=nc)
        classifications.append(dict(row))
        for metric in ("line", "branch"):
            # Even unavailable native endpoints cannot change the preflight denominator.
            universe = a.get("coverage", {}).get("universe", [])
            den = sum((t["end"] is None) == (metric == "line") for t in universe)
            key = (cell["module_id"], metric)
            _require(denominators.setdefault(key, den) == den, "Cross-repeat denominator mismatch")
            interval = None
            if eligible and den:
                ap = Fraction(
                    sum((t["end"] is None) == (metric == "line") for t in a["coverage"]["covered"]),
                    den,
                )
                if nc == "algorithmic_invalid_skip":
                    interval = (ap - 1, ap)
                else:
                    np = Fraction(
                        sum(
                            (t["end"] is None) == (metric == "line")
                            for t in n["coverage"]["covered"]
                        ),
                        den,
                    )
                    interval = (ap - np, ap - np)
            values.setdefault(key, []).append(interval)
            row[metric] = {
                "denominator": den,
                "difference": [_fraction(x) for x in interval] if interval else None,
                "status": "structural_na" if not den else ("bounded" if eligible else "unresolved"),
            }
        pairs.append(row)
    summaries = []
    bounds = {}
    for metric in ("line", "branch"):
        applicable, aggregate = [], []
        for module_id in sorted(module_ids):
            key = (module_id, metric)
            if not denominators[key]:
                summaries.append(
                    {"module_id": module_id, "metric": metric, "status": "structural_na"}
                )
                continue
            applicable.append(module_id)
            intervals = values[key]
            if any(v is None for v in intervals):
                summaries.append({"module_id": module_id, "metric": metric, "status": "unresolved"})
                continue
            known = [v for v in intervals if v is not None]
            mean = tuple(sum((v[i] for v in known), Fraction()) / len(repeats) for i in (0, 1))
            aggregate.append(mean)
            summaries.append(
                {
                    "module_id": module_id,
                    "metric": metric,
                    "status": "bounded",
                    "difference": [_fraction(x) for x in mean],
                }
            )
        bound = None
        if applicable and len(aggregate) == len(applicable):
            bound = tuple(
                sum((v[i] for v in aggregate), Fraction()) / len(applicable) for i in (0, 1)
            )
        bounds[metric] = {
            "applicable_module_ids": applicable,
            "structural_na_module_ids": sorted(module_ids - set(applicable)),
            "difference": [_fraction(x) for x in bound] if bound else None,
            "difference_pp": [float(x * 100) for x in bound] if bound else None,
            "strictly_positive_lower": bool(bound and bound[0] > 0),
        }
    positive = all(v["strictly_positive_lower"] for v in bounds.values())
    decision = (
        "evidence_incomplete"
        if not complete
        else "conservative_directional_pass"
        if positive and mechanism["passed"]
        else "not_passed"
    )
    return {
        "schema_version": 1,
        "scope": design["scope"],
        "design_sha256": _hash(design),
        "evidence_status": "complete" if complete else "evidence_incomplete",
        "adaptive_all_valid": all_valid,
        "classifications": classifications,
        "pairs": pairs,
        "modules": summaries,
        "bounds": bounds,
        "mechanism": mechanism,
        "decision": decision,
        "interpretation": "Fixed-sample worst-case completion; not a confidence interval",
    }
