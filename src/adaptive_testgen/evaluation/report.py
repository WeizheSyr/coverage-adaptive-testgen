"""Run-level metrics, matched contrasts and project-cluster uncertainty."""

from __future__ import annotations

import csv
import itertools
import json
import math
import random
from collections import Counter, defaultdict
from collections.abc import Sequence
from hashlib import sha256
from pathlib import Path
from statistics import mean, median, stdev
from typing import Any

from adaptive_testgen.schema import SCHEMA_VERSION, Coverage, stable_hash


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(
        path.read_text(),
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(f"Non-finite JSON number: {x}")),
    )
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return value


def _coverage(data: dict[str, Any]) -> Coverage:
    result = Coverage.from_dict(data)
    if not result.covered <= result.universe:
        raise ValueError("Covered targets outside coverage universe")
    for targets in (data["covered"], data["universe"]):
        if len(targets) != len({stable_hash(t) for t in targets}):
            raise ValueError("Duplicate target coordinates")
    return result


def _nonnegative(value: Any, name: str) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
    ):
        raise ValueError(f"Invalid {name}: {value}")
    return float(value)


def _usage_cost(usage: dict[str, Any], prices: dict[str, Any]) -> float:
    inputs = _nonnegative(usage["input_tokens"], "input tokens")
    output = _nonnegative(usage["output_tokens"], "output tokens")
    cached = _nonnegative(usage.get("cached_tokens", 0), "cached tokens")
    writes = _nonnegative(usage.get("cache_write_tokens", 0), "cache-write tokens")
    if cached + writes > inputs:
        raise ValueError("Cache tokens exceed input tokens")
    return (
        (inputs - cached - writes) * prices["input_per_million"]
        + output * prices["output_per_million"]
        + cached * prices["cached_per_million"]
        + writes * prices.get("cache_write_per_million", prices["input_per_million"])
    ) / 1e6


def _accounting(ledger_paths: list[Path], audit_dirs: list[Path]) -> dict[str, dict[str, Any]]:
    requests: dict[str, dict[str, Any]] = {}
    registered_runs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for path in ledger_paths:
        ledger = _load(path)
        if ledger.get("signature") != stable_hash(
            {"limits": ledger["limits"], "prices": ledger["prices"]}
        ):
            raise ValueError(f"Ledger signature mismatch: {path}")
        for run_id in ledger.get("runs", {}):
            registered_runs[run_id].append({"path": str(path), "prices": ledger["prices"]})
        for request_id, row in ledger["requests"].items():
            if request_id in requests:
                raise ValueError(f"Duplicate ledger request id: {request_id}")
            status = row["status"]
            if status not in {"completed", "pending", "unknown"}:
                raise ValueError(f"Unknown ledger status: {status}")
            entry = {**row, "ledger_path": str(path), "prices": ledger["prices"]}
            if status == "completed":
                actual = _usage_cost(row["usage"], ledger["prices"])
                if not math.isclose(actual, row["actual_usd"], rel_tol=1e-9, abs_tol=1e-12):
                    raise ValueError(f"Ledger cost/usage mismatch: {request_id}")
            requests[request_id] = entry
    seen_logs: set[str] = set()
    for directory in audit_dirs:
        for path in sorted(directory.glob("*.json")):
            log = _load(path)
            if "request_id" not in log or "run_id" not in log:
                continue
            request_id = log["request_id"]
            if request_id in seen_logs:
                raise ValueError(f"Duplicate audit request id: {request_id}")
            seen_logs.add(request_id)
            if request_id in requests:
                entry = requests[request_id]
                if entry["run_id"] != log["run_id"]:
                    raise ValueError("Audit/ledger run identity mismatch")
                if entry["status"] == "completed" and log.get("usage") != entry["usage"]:
                    raise ValueError("Audit/ledger usage mismatch")
                entry["audit_path"] = str(path)
            else:
                requests[request_id] = {**log, "audit_path": str(path), "ledger_path": None}
    by_run: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in requests.values():
        by_run[row["run_id"]].append(row)
    result = {}
    for run_id, rows in by_run.items():
        ledger_complete = all(row.get("ledger_path") for row in rows)
        actual_total = sum(row.get("actual_usd", 0) for row in rows) if ledger_complete else None
        reserved = (
            sum(row["reserved_usd"] for row in rows if row["status"] in {"pending", "unknown"})
            if ledger_complete
            else None
        )
        known = [row["usage"] for row in rows if "usage" in row]
        result[run_id] = {
            "actual_usd": actual_total,
            "reserved_usd": reserved,
            "cost_na_reason": None
            if ledger_complete
            else "audit logs lack complete price/reservation ledger",
            "calls": len(rows),
            "unknown_calls": sum(r["status"] in {"pending", "unknown"} for r in rows),
            "input_tokens_known": sum(u["input_tokens"] for u in known),
            "output_tokens_known": sum(u["output_tokens"] for u in known),
            "requests_with_usage": len(known),
            "calls_by_purpose": dict(Counter(r.get("purpose", "unspecified") for r in rows)),
            "price_snapshots": {
                stable_hash(r["prices"]): r["prices"] for r in rows if "prices" in r
            },
            "source_paths": sorted({r.get("ledger_path") or r["audit_path"] for r in rows}),
        }
    for run_id, ledgers in registered_runs.items():
        if run_id not in result:
            result[run_id] = {
                "actual_usd": 0.0, "reserved_usd": 0.0, "cost_na_reason": None,
                "calls": 0, "unknown_calls": 0, "input_tokens_known": 0, "output_tokens_known": 0,
                "requests_with_usage": 0, "calls_by_purpose": {},
                "price_snapshots": {stable_hash(item["prices"]): item["prices"] for item in ledgers},
                "source_paths": sorted({item["path"] for item in ledgers}),
                "zero_request_evidence": "Run registered in supplied ledger with no request records",
            }
    return result


def _validity(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    by_stage: dict[str, Counter[str]] = defaultdict(Counter)
    previous: dict[int, dict[str, Any]] = {}
    test_passed = test_collected = 0
    rounds: set[int] = set()
    for candidate in candidates:
        if candidate["round"] in rounds:
            raise ValueError("Duplicate candidate round")
        rounds.add(candidate["round"])
        session = candidate["session"]
        prior = previous.get(session)
        stage = (
            "initial"
            if prior is None
            else "refinement"
            if prior.get("accepted")
            else "format_repair"
            if prior["outcome"] == "syntax"
            else "runtime_repair"
            if prior["outcome"] != "passed"
            else "refinement"
        )
        by_stage[stage][candidate["outcome"]] += 1
        previous[session] = candidate
        execution = candidate.get("execution")
        if execution:
            test_passed += execution.get("passed", 0)
            test_collected += execution.get("collected", 0)
    passed = sum(c["outcome"] == "passed" for c in candidates)
    return {
        "candidate_count": len(candidates),
        "passed_candidates": passed,
        "salvage_attempts": sum(bool(c.get("salvage", {}).get("eligible")) for c in candidates),
        "admitted_salvaged_candidates": sum(
            bool(c.get("accepted")) and c.get("admission_policy") == "passing_test_subset_v1"
            for c in candidates
        ),
        "candidate_execution_validity": passed / len(candidates) if candidates else None,
        "validity_na_reason": None if candidates else "no generated candidates",
        "outcomes": dict(Counter(c["outcome"] for c in candidates)),
        "by_stage": {
            stage: {
                "count": sum(counts.values()),
                "outcomes": dict(counts),
                "execution_validity": counts["passed"] / sum(counts.values()),
            }
            for stage, counts in sorted(by_stage.items())
        },
        "test_cases_collected_across_attempts": test_collected,
        "test_cases_passed_across_attempts": test_passed,
        "test_case_pass_fraction": test_passed / test_collected if test_collected else None,
        "stage_scope": "inferred from previous candidate within session; retries are not independent runs",
    }


def _row(result: dict[str, Any], path: Path, accounting: dict[str, Any]) -> dict[str, Any]:
    if result.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported result schema")
    config = result["config"]
    fingerprint = result["fingerprints"]
    if fingerprint.get("config") != stable_hash(config):
        raise ValueError(f"Config fingerprint mismatch: {path}")
    final = _coverage(result["coverage"])
    initial = _coverage(result["initial_coverage"])
    if final.universe != initial.universe:
        raise ValueError("Initial and final coverage denominators differ")
    valid = result["valid"]
    execution = result.get("final_execution")
    if valid and execution is not None:
        if (
            execution["outcome"] != "passed"
            or _coverage(execution["coverage"]).to_dict() != final.to_dict()
        ):
            raise ValueError("Final execution does not support reported valid coverage")
    if valid and execution is None and final.covered:
        raise ValueError("Nonempty valid final coverage lacks suite execution")
    native_scope = result.get("candidate_validity_scope")
    native_observations = (native_scope == "unavailable_native_candidate_observations"
                           or result.get("baseline_kind") == "coverup_native")
    accepted: int | None
    if native_observations:
        if (native_scope != "unavailable_native_candidate_observations"
                or result.get("baseline_kind") != "coverup_native"
                or config.get("strategy") not in {"coverup", "coverup_native"}
                or not isinstance(result.get("baseline_generation_provenance"), dict)
                or not result["baseline_generation_provenance"]
                or result["candidates"] != [] or result["accepted_count"] is not None):
            raise ValueError("Invalid native candidate observation scope")
        native_files = result.get("native_accepted_test_files")
        if (not isinstance(native_files, list)
                or any(not isinstance(name, str) or not name for name in native_files)
                or len(set(native_files)) != len(native_files)):
            raise ValueError("Invalid native accepted test file inventory")
        accepted = None
        validity = {**_validity([]), **dict.fromkeys([
            "candidate_count", "passed_candidates", "test_cases_collected_across_attempts",
            "test_cases_passed_across_attempts",
        ])}
        validity["validity_na_reason"] = "native candidate observations unavailable"
        validity["stage_scope"] = "native acceptance history unavailable; final suite evaluated separately"
    else:
        accepted = sum(c["accepted"] for c in result["candidates"])
        if accepted != result["accepted_count"]:
            raise ValueError("Accepted count disagrees with candidates")
        validity = _validity(result["candidates"])
    if valid and not initial.covered <= final.covered:
        raise ValueError("Valid final suite lost initial coverage")
    model = {
        "identity": config.get("model_identity"),
        "config": config.get("model_config"),
        "decoding": config.get("decoding"),
    }
    variant = {
        k: config.get(k)
        for k in ("strategy", "history", "dependencies", "compression", "intervention")
    }
    if config.get("source_presentation", "reconstruct") != "reconstruct":
        variant["source_presentation"] = config["source_presentation"]
    # Preserve every other setting in protocol identity instead of silently pooling it.
    omitted = {
        "project_root",
        "project_id",
        "target_file",
        "qualname",
        "repeat",
        "strategy",
        "history",
        "dependencies",
        "compression",
        "initial_tests",
        "python",
        "module_name",
        "compression_runtime",
        "history_seed",
        "intervention",
        "source_presentation",
    }
    protocol = {k: v for k, v in config.items() if k not in omitted}
    row: dict[str, Any] = {
        "run_id": result["run_id"],
        "path": str(path),
        "file_sha256": sha256(path.read_bytes()).hexdigest(),
        "project": config.get("project_id", config["project_root"]),
        "target_file": config["target_file"],
        "qualname": config.get("qualname"),
        "repeat": config.get("repeat", 0),
        "budget": config.get("budget_label", "default"),
        "variant": variant,
        "variant_id": stable_hash(variant)[:12],
        "model": model,
        "model_id": stable_hash(model)[:12],
        "protocol_id": stable_hash(protocol),
        "protocol": protocol,
        "project_fingerprint": stable_hash(fingerprint.get("project")),
        "environment_fingerprint": stable_hash(fingerprint.get("environment")),
        "universe_fingerprint": stable_hash(initial.to_dict()["universe"]),
        "initial_fingerprint": stable_hash(initial.to_dict()),
        "initial_suite_fingerprint": stable_hash(config.get("initial_tests") or {}),
        "generator_fingerprint": stable_hash(fingerprint.get("generator")),
        "valid": valid,
        "exclusion_reason": None if valid else "final_suite_invalid",
        "stop_reason": result["stop_reason"],
        "accepted_count": accepted,
        "wall_seconds": _nonnegative(result["wall_seconds"], "wall seconds"),
        "wall_time_comparable": result.get("wall_time_comparable", True),
        "wall_time_source": result.get("wall_time_source", "recorded_run_timer"),
        "timing_scope": result.get("timing_scope"),
        "initialization_seconds": result.get("initialization_seconds"),
        "wall_overrun_seconds": result.get("wall_overrun_seconds"),
        "validity": validity,
        "cost": accounting.get(
            result["run_id"],
            {
                "actual_usd": None,
                "reserved_usd": None,
                "cost_na_reason": "no ledger or request audit supplied",
                "calls": None,
                "unknown_calls": None,
            },
        ),
    }
    if native_scope is not None:
        row["candidate_validity_scope"] = native_scope
    if native_observations:
        assert isinstance(native_files, list)  # Validated before constructing the row.
        row.update(baseline_kind=result["baseline_kind"], candidate_validity_scope=native_scope,
                   native_accepted_test_files=list(native_files),
                   native_accepted_test_file_count=len(native_files),
                   baseline_generation_provenance=result["baseline_generation_provenance"])
    for kind in ("line", "branch"):
        universe = {t for t in final.universe if t.kind == kind}
        before = initial.covered & universe
        after = final.covered & universe
        row[kind] = {
            "total": len(universe),
            "initial": len(before),
            "covered": len(after) if valid else None,
            "new": len(after - before) if valid else None,
            "rate": len(after) / len(universe) if valid and universe else None,
            "initial_rate": len(before) / len(universe) if universe else None,
            "new_rate": len(after - before) / len(universe) if valid and universe else None,
            "na_reason": "final_suite_invalid"
            if not valid
            else "zero_denominator"
            if not universe
            else None,
        }
    return row


def _aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row["protocol_id"], row["variant_id"])].append(row)
    summaries = []
    for (protocol, variant), members in sorted(groups.items()):
        summary: dict[str, Any] = {
            "protocol_id": protocol,
            "variant_id": variant,
            "variant": members[0]["variant"],
            "model": members[0]["model"],
            "runs": len(members),
            "valid_runs": sum(r["valid"] for r in members),
            "excluded_run_ids": [r["run_id"] for r in members if not r["valid"]],
        }
        for kind in ("line", "branch"):
            valid = [r[kind] for r in members if r[kind]["rate"] is not None]
            denominator = sum(m["total"] for m in valid)
            summary[kind] = {
                "n": len(valid),
                "macro": mean(m["rate"] for m in valid) if valid else None,
                "micro": sum(m["covered"] for m in valid) / denominator if denominator else None,
                "initial_macro": mean(m["initial_rate"] for m in valid) if valid else None,
                "new_macro": mean(m["new_rate"] for m in valid) if valid else None,
                "covered": sum(m["covered"] for m in valid),
                "total": denominator,
                "na_runs": [
                    {"run_id": r["run_id"], "reason": r[kind]["na_reason"]}
                    for r in members
                    if r[kind]["rate"] is None
                ],
            }
        summaries.append(summary)
    return summaries


def _paired(rows: list[dict[str, Any]], seed: int, samples: int) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[row["protocol_id"]].append(row)
    reports = []
    for protocol, members in sorted(groups.items()):
        by_variant: dict[str, dict[tuple[Any, ...], dict[str, Any]]] = defaultdict(dict)
        for row in members:
            key = (
                row["project"],
                row["target_file"],
                row["qualname"],
                row["repeat"],
                row["budget"],
            )
            if key in by_variant[row["variant_id"]]:
                raise ValueError("Duplicate experiment identity within variant")
            by_variant[row["variant_id"]][key] = row
        for a, b in itertools.combinations(sorted(by_variant), 2):
            left, right = by_variant[a], by_variant[b]
            pairs = left.keys() & right.keys()
            report: dict[str, Any] = {
                "protocol_id": protocol,
                "left": a,
                "right": b,
                "difference": "right minus left",
                "matched_runs": len(pairs),
                "unmatched_left": sorted(left[k]["run_id"] for k in left.keys() - right.keys()),
                "unmatched_right": sorted(right[k]["run_id"] for k in right.keys() - left.keys()),
            }
            for key in pairs:
                for field in (
                    "project_fingerprint",
                    "environment_fingerprint",
                    "universe_fingerprint",
                    "initial_fingerprint",
                    "initial_suite_fingerprint",
                    "generator_fingerprint",
                ):
                    if left[key][field] != right[key][field]:
                        raise ValueError(f"Conflicting paired input {field}: {key}")
            for kind in ("line", "branch"):
                clusters: dict[str, list[float]] = defaultdict(list)
                excluded = []
                for key in sorted(pairs, key=str):
                    lrate, rrate = left[key][kind]["rate"], right[key][kind]["rate"]
                    if lrate is None or rrate is None:
                        excluded.append(
                            {
                                "left": left[key]["run_id"],
                                "right": right[key]["run_id"],
                                "reason": "invalid final suite or zero denominator",
                            }
                        )
                    else:
                        clusters[str(key[0])].append(rrate - lrate)
                means = [mean(values) for _, values in sorted(clusters.items())]
                interval = None
                if len(means) >= 2:
                    rng = random.Random(seed)
                    boot = sorted(mean(rng.choices(means, k=len(means))) for _ in range(samples))
                    interval = [boot[int((samples - 1) * 0.025)], boot[int((samples - 1) * 0.975)]]
                report[kind] = {
                    "paired_run_n": sum(map(len, clusters.values())),
                    "project_n": len(means),
                    "project_macro_difference": mean(means) if means else None,
                    "paired_run_mean_difference": mean(
                        list(itertools.chain.from_iterable(clusters.values()))
                    )
                    if means
                    else None,
                    "ci95": interval,
                    "ci_na_reason": None if interval else "fewer than two independent projects",
                    "excluded_pairs": excluded,
                    "estimator": "equal-project mean of paired run differences; resample projects",
                }
            reports.append(report)
    return reports


def _repeat_variability(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Descriptive variation within a fixed task/variant/budget, never across candidates."""
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = tuple(row[name] for name in ("protocol_id", "variant_id", "project", "target_file", "qualname", "budget"))
        groups[key].append(row)
    reports = []
    for key, members in sorted(groups.items(), key=lambda item: str(item[0])):
        members.sort(key=lambda row: row["repeat"])
        if len({row["repeat"] for row in members}) != len(members):
            raise ValueError("Duplicate repeat ID within task/variant/budget")
        for field in ("project_fingerprint", "environment_fingerprint", "universe_fingerprint",
                      "initial_fingerprint", "initial_suite_fingerprint", "generator_fingerprint"):
            if len({row[field] for row in members}) > 1:
                raise ValueError(f"Conflicting repeat input {field}: {key}")
        metrics: dict[str, Any] = {}
        for metric in ("line_rate", "branch_rate", "actual_usd", "wall_seconds", "candidate_execution_validity"):
            observations = []
            excluded = []
            for row in members:
                reason = None
                if metric in {"line_rate", "branch_rate"}:
                    kind = metric.removesuffix("_rate")
                    value, reason = row[kind]["rate"], row[kind]["na_reason"]
                elif metric == "actual_usd":
                    value = row["cost"]["actual_usd"]
                    reason = row["cost"].get("cost_na_reason")
                    if row["cost"].get("unknown_calls"):
                        value, reason = None, "unknown_or_pending_spend"
                elif metric == "candidate_execution_validity":
                    value = row["validity"][metric]
                    reason = row["validity"]["validity_na_reason"]
                else:
                    value = row[metric]
                    if metric == "wall_seconds" and not row["wall_time_comparable"]:
                        value, reason = None, "incomparable_wall_time"
                if value is None:
                    excluded.append({"run_id": row["run_id"], "repeat": row["repeat"], "reason": reason})
                else:
                    observations.append({"run_id": row["run_id"], "repeat": row["repeat"], "value": value})
            values = [item["value"] for item in observations]
            metrics[metric] = {"n": len(values), "mean": mean(values) if values else None,
                               "sample_sd": stdev(values) if len(values) >= 2 else None,
                               "median": median(values) if values else None,
                               "min": min(values) if values else None, "max": max(values) if values else None,
                               "sd_na_reason": None if len(values) >= 2 else "fewer_than_two_observed_repeats",
                               "observations": observations, "excluded": excluded}
        reports.append({**dict(zip(("protocol_id", "variant_id", "project", "target_file", "qualname", "budget"), key, strict=True)),
                        "repeat_ids": [row["repeat"] for row in members], "run_count": len(members),
                        "labels": members[0].get("labels", {}), "metrics": metrics,
                        "scope": "Descriptive independent-run repeat variation within fixed task/variant/budget; no candidate-level replication"})
    return reports


def build_report(
    result_paths: list[str | Path],
    *,
    ledger_paths: tuple[str | Path, ...] = (),
    audit_dirs: tuple[str | Path, ...] = (),
    expected_hashes: dict[str, str] | None = None,
    seed: int = 0,
    bootstrap_samples: int = 2000,
    target_metadata: dict[tuple[str, str, str | None], dict[str, str]] | None = None,
    expected_run_ids: Sequence[str] | None = None,
    batch_status_paths: tuple[str | Path, ...] = (),
) -> dict[str, Any]:
    if bootstrap_samples < 100:
        raise ValueError("At least 100 bootstrap samples required")
    accounting = _accounting([Path(p) for p in ledger_paths], [Path(p) for p in audit_dirs])
    rows = []
    run_ids: set[str] = set()
    for value in sorted(result_paths, key=str):
        path = Path(value)
        result = _load(path)
        digest = sha256(path.read_bytes()).hexdigest()
        if expected_hashes is not None:
            if str(path) not in expected_hashes or expected_hashes[str(path)] != digest:
                raise ValueError(f"Result checksum missing or mismatched: {path}")
        checkpoint_path = path.parent / "checkpoint.json"
        if checkpoint_path.exists():
            checkpoint = _load(checkpoint_path)
            if checkpoint.get("schema_version") != SCHEMA_VERSION or checkpoint.get(
                "sha256"
            ) != stable_hash(checkpoint["state"]):
                raise ValueError(f"Checkpoint checksum/schema mismatch: {checkpoint_path}")
            if checkpoint["state"].get("result") != result:
                raise ValueError("Result differs from completed checkpoint")
        if result["run_id"] in run_ids:
            raise ValueError(f"Duplicate run id: {result['run_id']}")
        run_ids.add(result["run_id"])
        row = _row(result, path, accounting)
        key = (row["project"], row["target_file"], row["qualname"])
        row["labels"] = dict((target_metadata or {}).get(key, {}))
        if any(not isinstance(name, str) or not isinstance(value, str) for name, value in row["labels"].items()):
            raise ValueError("Target labels must map strings to strings")
        rows.append(row)
    rows.sort(key=lambda r: r["run_id"])
    task_statuses: dict[str, dict[str, Any]] = {}
    for status_path in batch_status_paths:
        records = json.loads(Path(status_path).read_text())
        if not isinstance(records, list):
            raise ValueError("Batch status must be a list of task records")
        for record in records:
            task_id = record.get("task_id")
            if not isinstance(task_id, str) or not task_id or record.get("status") not in {"completed", "failed", "pending", "running", "cancelled"}:
                raise ValueError("Invalid batch task status record")
            if task_id in task_statuses:
                raise ValueError(f"Duplicate batch task id; supply only one status snapshot: {task_id}")
            task_statuses[task_id] = {"status": record["status"], "error_type": record.get("error_type"),
                                      "path": str(status_path)}
    expected = set(expected_run_ids) if expected_run_ids is not None else set(task_statuses)
    if expected_run_ids is not None and (len(expected) != len(expected_run_ids) or any(not isinstance(run_id, str) or not run_id for run_id in expected)):
        raise ValueError("Expected run IDs must be unique nonempty strings")
    completion_checked = expected_run_ids is not None or bool(batch_status_paths)
    missing_results = []
    for run_id in sorted(expected - run_ids):
        status = task_statuses.get(run_id, {})
        missing_results.append({"run_id": run_id, "reason": "task_failed_before_result" if status.get("status") == "failed"
                                else "completed_status_missing_result_file" if status.get("status") == "completed"
                                else "no_result_file", "scheduler_status": status.get("status"),
                                "error_type": status.get("error_type"), "batch_status_path": status.get("path")})
    completion = {"checked": completion_checked, "expected_count": len(expected) if completion_checked else None,
                  "provided_result_count": len(rows), "missing_results": missing_results,
                  "unexpected_result_run_ids": sorted(run_ids - expected) if completion_checked else [],
                  "scheduler_failures": [{"run_id": run_id, **record} for run_id, record in sorted(task_statuses.items()) if record["status"] == "failed"],
                  "scheduler_ids_outside_expected": sorted(set(task_statuses) - expected) if expected_run_ids is not None else [],
                  "scope": "Missing tasks are separate evidence records, never fabricated coverage/cost rows"}
    recommendations = []
    if missing_results:
        recommendations.append(f"{len(missing_results)} expected runs lack result files; retain and investigate task failure/missing-output records before complete-matrix claims.")
    invalid = sum(not row["valid"] for row in rows)
    unknown = sum((row["cost"].get("unknown_calls") or 0) for row in rows)
    if invalid:
        recommendations.append(
            f"{invalid} runs have invalid final suites; investigate execution/stability before scaling."
        )
    if unknown:
        recommendations.append(
            f"{unknown} requests have unknown/pending spend; reconcile before budget extrapolation."
        )
    if any(row["cost"]["actual_usd"] is None for row in rows):
        recommendations.append(
            "Supply complete request ledgers before estimating full-experiment API cost."
        )
    repeats: dict[tuple[Any, ...], set[int]] = defaultdict(set)
    for row in rows:
        repeats[
            (
                row["protocol_id"],
                row["variant_id"],
                row["project"],
                row["target_file"],
                row["qualname"],
            )
        ].add(row["repeat"])
    if any(len(values) < 2 for values in repeats.values()):
        recommendations.append(
            "Some method/task cells have fewer than two independent repeat IDs; collect repeats before variability claims."
        )
    if len({r["project"] for r in rows}) < 2:
        recommendations.append(
            "Fewer than two projects: project-cluster confidence intervals are unavailable."
        )
    subgroups = []
    for label in sorted({name for row in rows for name in row["labels"]}):
        for value in sorted({row["labels"][label] for row in rows if label in row["labels"]}):
            subset = [row for row in rows if row["labels"].get(label) == value]
            subgroups.append({"label": label, "value": value, "runs": len(subset),
                              "summaries": _aggregate(subset), "paired": _paired(subset, seed, bootstrap_samples),
                              "unlabelled_run_ids": [row["run_id"] for row in rows if label not in row["labels"]]})
    return {
        "schema_version": 1,
        "inputs": len(rows),
        "runs": rows,
        "completion": completion,
        "summaries": _aggregate(rows),
        "paired": _paired(rows, seed, bootstrap_samples),
        "repeat_variability": _repeat_variability(rows),
        "subgroups": subgroups,
        "label_scope": "Caller-provided target labels; thresholds must be predefined externally, not inferred from outcomes",
        "bootstrap": {
            "seed": seed,
            "samples": bootstrap_samples,
            "unit": "project",
            "interval": "percentile 95%",
        },
        "recommendations": recommendations,
        "accounting_unmatched_run_ids": sorted(set(accounting) - run_ids),
        "verification": "file SHA256 recorded; optional external hashes and adjacent completed checkpoint verified",
        "scope": "run results only; no substitution, imputation, best-of selection or candidate-level pseudo-replication",
    }


def write_report(report: dict[str, Any], output: str | Path, *, plots: bool = False) -> list[str]:
    directory = Path(output)
    directory.mkdir(parents=True, exist_ok=True)
    names = ["report.json", "runs.csv", "table.md", "repeat_variability.csv"]
    if plots:
        names.extend(["coverage_endpoints.png", "coverage_endpoints.pdf"])
    if any((directory / name).exists() for name in names):
        raise FileExistsError("Report artifacts already exist; choose a new output directory")
    # Validate optional dependency before emitting a partial report.
    plt = None
    if plots:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plotlib

        plt = plotlib
    (directory / "report.json").write_text(
        json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
    columns = [
        "run_id",
        "project",
        "target_file",
        "qualname",
        "repeat",
        "budget",
        "protocol_id",
        "variant_id",
        "model_id",
        "valid",
        "exclusion_reason",
        "stop_reason",
        "line_total",
        "line_initial",
        "line_new",
        "line_covered",
        "line_rate",
        "line_na_reason",
        "branch_total",
        "branch_initial",
        "branch_new",
        "branch_covered",
        "branch_rate",
        "branch_na_reason",
        "candidate_count",
        "passed_candidates",
        "candidate_execution_validity",
        "validity_na_reason",
        "accepted_count",
        "native_accepted_test_file_count",
        "wall_seconds",
        "wall_time_comparable",
        "wall_time_source",
        "timing_scope",
        "initialization_seconds",
        "wall_overrun_seconds",
        "actual_usd",
        "reserved_usd",
        "cost_na_reason",
        "calls",
        "unknown_calls",
        "file_sha256",
    ]
    with (directory / "runs.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in report["runs"]:
            flat = {k: row.get(k) for k in columns}
            for kind in ("line", "branch"):
                flat.update(
                    {
                        f"{kind}_{k}": row[kind][k]
                        for k in ("total", "initial", "new", "covered", "rate", "na_reason")
                    }
                )
            for key in ("candidate_count", "passed_candidates", "candidate_execution_validity", "validity_na_reason"):
                flat[key] = row["validity"][key]
            flat.update(
                {
                    key: row["cost"].get(key)
                    for key in (
                        "actual_usd",
                        "reserved_usd",
                        "cost_na_reason",
                        "calls",
                        "unknown_calls",
                    )
                }
            )
            writer.writerow(flat)

    with (directory / "repeat_variability.csv").open("w", newline="") as stream:
        fields = ["protocol_id", "variant_id", "project", "target_file", "qualname", "budget",
                  "metric", "n", "mean", "sample_sd", "median", "min", "max", "sd_na_reason"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for cell in report["repeat_variability"]:
            for metric, statistics in cell["metrics"].items():
                writer.writerow({**{name: cell[name] for name in fields[:6]}, "metric": metric,
                                 **{name: statistics[name] for name in fields[7:]}})

    def percent(value: float | None) -> str:
        return "NA" if value is None else f"{100 * value:.2f}%"

    table = [
        "# Run-level evaluation",
        "",
        "Invalid final suites and zero denominators are explicit NA. Repeats remain separate runs.",
        "",
        "| Protocol | Variant | Valid/all runs | Line macro | Line micro | Branch macro | Branch micro |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for summary in report["summaries"]:
        label = "/".join(
            str(summary["variant"].get(k)) for k in ("strategy", "history", "dependencies")
        )
        if "source_presentation" in summary["variant"]:
            label += "/" + summary["variant"]["source_presentation"]
        table.append(
            f"| {summary['protocol_id'][:12]} | {label} | {summary['valid_runs']}/{summary['runs']} | "
            f"{percent(summary['line']['macro'])} | {percent(summary['line']['micro'])} | "
            f"{percent(summary['branch']['macro'])} | {percent(summary['branch']['micro'])} |"
        )
    table.extend(["", "## Data-driven next steps", ""])
    table.extend("- " + text for text in report["recommendations"])
    table.extend(
        [
            "",
            "See repeat_variability.csv and report.json for within-task repeat spread, subgroup labels, paired contrasts, cluster intervals, exclusions, repair stages and accounting provenance.",
        ]
    )
    (directory / "table.md").write_text("\n".join(table) + "\n")
    if plt is not None:
        fig, axes = plt.subplots(2, 2, figsize=(10, 7), constrained_layout=True)
        group_keys = sorted({(r["protocol_id"], r["variant_id"]) for r in report["runs"]})
        for index, (protocol, variant) in enumerate(group_keys):
            members = [
                r
                for r in report["runs"]
                if r["protocol_id"] == protocol and r["variant_id"] == variant
            ]
            label = f"{members[0]['variant']['strategy']}/{members[0]['variant']['history']} {protocol[:6]}"
            if "source_presentation" in members[0]["variant"]:
                label += "/" + members[0]["variant"]["source_presentation"]
            for y, kind in enumerate(("line", "branch")):
                for x, dimension in enumerate(("actual_usd", "wall_seconds")):
                    selected = [
                        r
                        for r in members
                        if r[kind]["rate"] is not None
                        and (
                            (dimension == "wall_seconds" and r["wall_time_comparable"])
                            or (
                                dimension == "actual_usd"
                                and r["cost"]["actual_usd"] is not None
                                and r["cost"].get("unknown_calls") == 0
                            )
                        )
                    ]
                    xs = [
                        r["wall_seconds"]
                        if dimension == "wall_seconds"
                        else r["cost"]["actual_usd"]
                        for r in selected
                    ]
                    axes[y, x].scatter(
                        xs,
                        [r[kind]["rate"] for r in selected],
                        label=label,
                        color=f"C{index % 10}",
                        alpha=0.8,
                    )
                    axes[y, x].set(
                        xlabel="Total wall seconds"
                        if dimension == "wall_seconds"
                        else "Settled API cost (USD)",
                        ylabel=f"Final {kind} coverage",
                        ylim=(-0.02, 1.02),
                    )
                    axes[y, x].grid(alpha=0.2)
        if group_keys:
            axes[0, 0].legend(fontsize=7)
        fig.suptitle("Independent run endpoints (not within-run trajectories)")
        fig.savefig(directory / "coverage_endpoints.png", dpi=200)
        fig.savefig(directory / "coverage_endpoints.pdf")
        plt.close(fig)
    return [str(directory / name) for name in names]
