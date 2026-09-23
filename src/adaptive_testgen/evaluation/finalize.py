"""Read-only generation recovery: derive fresh metrics without resuming model calls."""
from __future__ import annotations

import ast
import json
import subprocess
import time
from hashlib import sha256
from pathlib import Path
from typing import Any

from adaptive_testgen.analysis.source import select_target
from adaptive_testgen.execution import Runner
from adaptive_testgen.generation.engine import RunConfig, code_provenance, project_hashes
from adaptive_testgen.runtime.storage import atomic_json
from adaptive_testgen.schema import SCHEMA_VERSION, Coverage, ExecutionResult, stable_hash


def environment_fingerprint(python: str) -> str:
    """Match the generator's recorded SUT environment calculation exactly."""
    packages = subprocess.run([python, "-m", "pip", "freeze", "--all"], capture_output=True,
                              text=True, check=True, timeout=60)
    interpreter = subprocess.run([python, "-c", "import sys,platform; print(sys.version); print(platform.platform())"],
                                 capture_output=True, text=True, check=True, timeout=60)
    metadata = Path(python).resolve().parent.parent / "conda-meta"
    conda = {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(metadata.glob("*.json"))}
    return stable_hash({"pip": packages.stdout.splitlines(), "python": interpreter.stdout, "conda": conda})


def _reference(path: Path) -> dict[str, Any]:
    return {"path": str(path.resolve()), "sha256": sha256(path.read_bytes()).hexdigest()}


def _terminal_requests(state: dict[str, Any], directories: list[Path]) -> list[dict[str, Any]]:
    matches = []
    for directory in directories:
        for path in directory.glob("*.json"):
            record = json.loads(path.read_text())
            if record.get("run_id") != state["run_id"] or record.get("http_status") != 400:
                continue
            if record.get("provider_error", {}).get("error", {}).get("code") != "invalid_prompt":
                continue
            request = record.get("request", {})
            purpose = "format_repair" if state.get("format_errors") else "generation"
            operation = stable_hash({"run_id": state["run_id"], "purpose": purpose, "payload": request})
            if (record.get("purpose") != purpose or record.get("operation_id") != operation
                    or request.get("input") != state["messages"]):
                continue
            matches.append({**_reference(path), "request_id": record["request_id"],
                            "operation_id": operation, "http_status": 400, "error_code": "invalid_prompt",
                            "status": record.get("status"), "mtime": path.stat().st_mtime})
    return sorted(matches, key=lambda row: (row["mtime"], row["request_id"]))


def finalize_checkpoint(checkpoint: Path, output_root: Path, *,
                        audit_dirs: list[Path] | None = None,
                        expected_evaluation_provenance: dict[str, Any] | None = None) -> dict[str, Any]:
    """Write a NEW derived result; original checkpoints/results/audits are immutable inputs.

    An incomplete checkpoint is supported only for a matching terminal invalid_prompt
    rejection. This function never creates a generation checkpoint or touches a ledger.
    """
    started = time.monotonic()
    evaluator = code_provenance()
    if expected_evaluation_provenance is not None and evaluator != expected_evaluation_provenance:
        raise ValueError("Evaluator differs from the frozen batch provenance")
    checkpoint = checkpoint.resolve()
    output_root = output_root.resolve()
    if output_root.is_relative_to(checkpoint.parent):
        raise ValueError("Derived outputs must not be written into the source run")
    reference = _reference(checkpoint)
    envelope = json.loads(checkpoint.read_text())
    if envelope.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported checkpoint schema")
    state = envelope["state"]
    if envelope.get("sha256") != stable_hash(state):
        raise ValueError("Checkpoint checksum mismatch")
    # A committed terminal result may retain an over-limit tool reply. Replay
    # only the accepted suite; never consume or execute this pending response.
    if state.get("pending") is not None and state.get("result") is None:
        raise ValueError("Pending responses cannot be finalized without generation recovery")
    config_data = state["config"]
    config = RunConfig(**config_data)
    config.validate()
    fingerprints = state["fingerprints"]
    if fingerprints["config"] != stable_hash(config_data) or state["run_id"] != stable_hash(config_data)[:24]:
        raise ValueError("Config/run identity mismatch")
    output = output_root / state["run_id"]
    if output.exists():
        raise FileExistsError(f"Derived run already exists: {output}")
    if config.backend != "bubblewrap":
        raise ValueError("Offline finalization requires the production Bubblewrap backend")
    root = Path(config.project_root).resolve()
    if project_hashes(root) != fingerprints["project"]:
        raise ValueError("Original source hashes changed")
    environment = environment_fingerprint(config.python)
    if environment != fingerprints["environment"]:
        raise ValueError("Original SUT environment fingerprint changed")
    original = state.get("result")
    original_path = checkpoint.parent / "result.json"
    result_reference = _reference(original_path) if original_path.exists() else None
    if original_path.exists() and json.loads(original_path.read_text()) != original:
        raise ValueError("Original result file disagrees with committed checkpoint")
    terminal = []
    if original is not None:
        stop_reason = original["stop_reason"]
        generation_wall = original["wall_seconds"]
        wall_source = "original_completed_result"
        wall_comparable = True
    else:
        terminal = _terminal_requests(state, audit_dirs or [])
        if not terminal:
            raise ValueError("Unsupported nonterminal incomplete checkpoint: no matching durable HTTP400 invalid_prompt")
        stop_reason = "prompt_rejected"
        generation_wall = terminal[0]["mtime"] - state["started_at"]
        if generation_wall < 0:
            raise ValueError("Terminal audit timestamp precedes generation start")
        wall_source = "terminal_audit_mtime_proxy"
        wall_comparable = False
    source = (root / config.target_file).read_text()
    node = select_target(ast.parse(source), config.qualname)
    first = min([getattr(node, "lineno", 1), *[d.lineno for d in getattr(node, "decorator_list", [])]])
    last = getattr(node, "end_lineno", len(source.splitlines()))

    def scope(coverage: Coverage) -> Coverage:
        universe = {t for t in coverage.universe if t.path == config.target_file and first <= t.line <= last}
        return Coverage(universe, coverage.covered & universe)

    runner = Runner(root, config.python, config.timeout, backend="bubblewrap")

    def replay(tests: dict[str, str]) -> ExecutionResult:
        execution = runner.stable_suite(tests, [config.target_file], config.stability_repeats)
        execution.coverage = scope(execution.coverage)
        if not execution.coverage.universe:
            raise ValueError(f"Remeasurement could not establish a coverage universe: {execution.outcome}")
        return execution

    initial_suite = config.initial_tests or {}
    initial_execution = replay(initial_suite)
    initial = initial_execution.coverage
    if initial_execution.outcome != ("passed" if initial_suite else "no_tests"):
        raise ValueError(f"Initial suite is not valid: {initial_execution.outcome}")
    if initial.to_dict() != Coverage.from_dict(state["initial_coverage"]).to_dict():
        raise ValueError("Fresh initial coverage differs from the recorded common starting state")
    final_execution = replay(state["suite"])
    final = final_execution.coverage
    if final.universe != initial.universe:
        raise ValueError("Initial/final coverage denominators differ")
    final_ok = final_execution.outcome == ("passed" if state["suite"] else "no_tests")
    final_ok = final_ok and initial.covered <= final.covered
    if not final_ok:
        final.covered.clear()
    if project_hashes(root) != fingerprints["project"] or _reference(checkpoint) != reference:
        raise ValueError("Source or checkpoint changed during offline evaluation")
    if result_reference is not None and _reference(original_path) != result_reference:
        raise ValueError("Original result changed during offline evaluation")
    for audit in terminal:
        if _reference(Path(audit["path"]))["sha256"] != audit["sha256"]:
            raise ValueError("Terminal audit changed during offline evaluation")
    if code_provenance() != evaluator:
        raise ValueError("Evaluator changed during offline remeasurement")
    comparison = None if original is None else {
        "coverage_equal": Coverage.from_dict(original["coverage"]).to_dict() == final.to_dict(),
        "initial_coverage_equal": Coverage.from_dict(original["initial_coverage"]).to_dict() == initial.to_dict(),
        "valid_equal": original["valid"] == final_ok,
    }
    result = {
        "schema_version": SCHEMA_VERSION, "run_id": state["run_id"], "config": config_data,
        "fingerprints": fingerprints, "stop_reason": stop_reason, "valid": final_ok,
        "coverage": final.to_dict(), "initial_coverage": initial.to_dict(),
        "final_execution": final_execution.to_dict() if state["suite"] or not final_ok else None,
        "candidates": state["candidates"], "contexts": state["contexts"],
        "accepted_count": sum(c["accepted"] for c in state["candidates"]),
        "wall_seconds": generation_wall, "wall_time_source": wall_source,
        "wall_time_comparable": wall_comparable,
        "original_source_checkpoint": {**reference, "state_sha256": envelope["sha256"]},
        "original_source_result": result_reference,
        "terminal_request_refs": terminal,
        "evaluation_provenance": {
            "kind": "offline_derived_finalization", "generator": evaluator,
            "environment": environment, "backend": "bubblewrap",
            "elapsed_seconds": time.monotonic() - started, "api_calls": 0,
            "generation_fingerprint_preserved": True, "initial_execution": initial_execution.to_dict(),
            "empty_suite_execution": final_execution.to_dict() if not state["suite"] else None,
            "original_result_comparison": comparison,
            "generation_wall_caveat": "Preserved original measurement scope; frozen generators may exclude initialization"
            if original is not None else "Filesystem mtime proxy, not exact end-to-end generation wall time",
        },
    }
    output.mkdir(parents=True, exist_ok=False)
    atomic_json(output / "result.json", result)
    atomic_json(output / "accepted_suite.json", state["suite"])
    return result
