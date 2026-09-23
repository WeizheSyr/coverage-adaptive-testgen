"""Offline finalization preserves original artifacts and requires terminal evidence."""
from __future__ import annotations

import asyncio
import json
from hashlib import sha256

import pytest

from adaptive_testgen.evaluation.finalize import finalize_checkpoint
from adaptive_testgen.generation.engine import GenerationRun, RunConfig
from adaptive_testgen.generation.models import ReplayModel
from adaptive_testgen.runtime.storage import atomic_json
from adaptive_testgen.schema import Coverage, ModelReply, stable_hash

FIRST = "from subject import first\ndef test_first():\n    assert first() == 1\n"
SECOND = "from subject import second\ndef test_second():\n    assert second() == 2\n"


def setup_run(tmp_path, replies):
    source = tmp_path / "project"
    source.mkdir()
    (source / "subject.py").write_text("def first():\n    return 1\ndef second():\n    return 2\n")
    config = RunConfig(str(source), "subject.py", max_rounds=3)
    output = tmp_path / "original"
    try:
        asyncio.run(GenerationRun(config, ReplayModel(replies), output).run())
    except RuntimeError as error:
        assert "Replay exhausted" in str(error)
    return output / "checkpoint.json"


def add_rejection(checkpoint, directory, *, match=True):
    state = json.loads(checkpoint.read_text())["state"]
    request = {"model": "replay", "input": state["messages"] if match else [{"role": "user", "content": "unrelated"}]}
    purpose = "format_repair" if state["format_errors"] else "generation"
    record = {"run_id": state["run_id"], "request_id": "terminal", "purpose": purpose,
              "request": request, "status": "unknown", "http_status": 400,
              "provider_error": {"error": {"code": "invalid_prompt"}},
              "operation_id": stable_hash({"run_id": state["run_id"], "purpose": purpose, "payload": request})}
    atomic_json(directory / "terminal.json", record)
    return record


def hashes(root):
    return {str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


def test_completed_run_is_remeasured_with_separate_provenance(tmp_path):
    checkpoint = setup_run(tmp_path, [FIRST, SECOND])
    original = json.loads((checkpoint.parent / "result.json").read_text())
    before = hashes(checkpoint.parent)
    result = finalize_checkpoint(checkpoint, tmp_path / "derived")
    assert hashes(checkpoint.parent) == before
    assert result["valid"] and result["coverage"] == original["coverage"]
    assert result["fingerprints"] == original["fingerprints"]
    assert result["evaluation_provenance"]["kind"] == "offline_derived_finalization"
    assert result["evaluation_provenance"]["api_calls"] == 0
    assert all(result["evaluation_provenance"]["original_result_comparison"].values())
    assert result["wall_seconds"] == original["wall_seconds"]
    assert result["original_source_result"]["sha256"] == before["result.json"]
    derived = tmp_path / "derived" / result["run_id"]
    assert (derived / "result.json").is_file() and not (derived / "checkpoint.json").exists()
    with pytest.raises(FileExistsError):
        finalize_checkpoint(checkpoint, tmp_path / "derived")


@pytest.mark.parametrize("replies", [[], [FIRST]])
def test_rejected_partial_keeps_actual_accepted_coverage_and_originals(tmp_path, replies):
    checkpoint = setup_run(tmp_path, replies)
    audit = tmp_path / "audit"
    add_rejection(checkpoint, audit)
    originals = hashes(checkpoint.parent), hashes(audit)
    result = finalize_checkpoint(checkpoint, tmp_path / "derived", audit_dirs=[audit])
    assert (hashes(checkpoint.parent), hashes(audit)) == originals
    assert result["stop_reason"] == "prompt_rejected" and result["valid"]
    assert result["accepted_count"] == len(replies)
    assert bool(Coverage.from_dict(result["coverage"]).covered) == bool(replies)
    assert Coverage.from_dict(result["coverage"]).missing
    assert result["wall_time_source"] == "terminal_audit_mtime_proxy"
    assert not result["wall_time_comparable"]
    assert result["terminal_request_refs"][0]["request_id"] == "terminal"
    assert result["terminal_request_refs"][0]["status"] == "unknown"
    assert result["original_source_result"] is None


def test_unrelated_http_failure_does_not_authorize_finalization(tmp_path):
    checkpoint = setup_run(tmp_path, [FIRST])
    audit = tmp_path / "audit"
    add_rejection(checkpoint, audit, match=False)
    with pytest.raises(ValueError, match="nonterminal"):
        finalize_checkpoint(checkpoint, tmp_path / "derived", audit_dirs=[audit])
    assert not (tmp_path / "derived").exists()


def test_source_drift_rejected(tmp_path):
    checkpoint = setup_run(tmp_path, [FIRST, SECOND])
    (tmp_path / "project/subject.py").write_text("def first(): return -1\n")
    with pytest.raises(ValueError, match="source hashes"):
        finalize_checkpoint(checkpoint, tmp_path / "derived")


def test_environment_drift_rejected(tmp_path, monkeypatch):
    checkpoint = setup_run(tmp_path, [FIRST, SECOND])
    monkeypatch.setattr("adaptive_testgen.evaluation.finalize.environment_fingerprint", lambda _: "different")
    with pytest.raises(ValueError, match="environment fingerprint"):
        finalize_checkpoint(checkpoint, tmp_path / "derived")


@pytest.mark.parametrize("mutation, expected", [("checksum", "checksum"), ("pending", "Pending")])
def test_invalid_or_pending_checkpoint_rejected(tmp_path, mutation, expected):
    checkpoint = setup_run(tmp_path, [FIRST])
    envelope = json.loads(checkpoint.read_text())
    envelope["state"]["pending"] = {"text": "unprocessed reply"}
    if mutation != "checksum":
        envelope["sha256"] = stable_hash(envelope["state"])
    checkpoint.write_text(json.dumps(envelope))
    with pytest.raises(ValueError, match=expected):
        finalize_checkpoint(checkpoint, tmp_path / "derived")


def test_fresh_failure_invalidates_previously_successful_result(tmp_path, monkeypatch):
    checkpoint = setup_run(tmp_path, [FIRST, SECOND])
    from adaptive_testgen.execution import Runner
    actual = Runner.stable_suite

    def failure(self, tests, *args):
        result = actual(self, tests, *args)
        if tests:
            result.outcome = "assertion"
            result.coverage.covered.clear()
        return result

    monkeypatch.setattr(Runner, "stable_suite", failure)
    result = finalize_checkpoint(checkpoint, tmp_path / "derived")
    assert not result["valid"] and not Coverage.from_dict(result["coverage"]).covered
    assert not result["evaluation_provenance"]["original_result_comparison"]["valid_equal"]


def test_batch_evaluator_drift_is_rejected_before_writing(tmp_path, monkeypatch):
    monkeypatch.setattr("adaptive_testgen.evaluation.finalize.code_provenance", lambda: {"commit": "changed"})
    with pytest.raises(ValueError, match="frozen batch"):
        finalize_checkpoint(tmp_path / "unused-checkpoint.json", tmp_path / "derived",
                            expected_evaluation_provenance={"commit": "frozen"})
    assert not (tmp_path / "derived").exists()


def test_completed_tool_limit_retains_pending_without_consuming_it(tmp_path, monkeypatch):
    call = {"type": "function_call", "name": "get_info", "call_id": "lookup",
            "arguments": json.dumps({"module": "subject", "symbol": "second"})}
    checkpoint = setup_run(tmp_path, [FIRST, *[ModelReply("", tool_calls=[call]) for _ in range(5)]])
    state = json.loads(checkpoint.read_text())["state"]
    assert state["result"]["stop_reason"] == "tool_limit"
    assert state["pending"]["tool_calls"] == [call]
    assert state["result"]["accepted_count"] == 1
    before = hashes(checkpoint.parent)

    async def forbidden_generation(*args, **kwargs):
        pytest.fail("Offline finalization must not resume generation")

    monkeypatch.setattr(ReplayModel, "generate", forbidden_generation)
    result = finalize_checkpoint(checkpoint, tmp_path / "derived")
    assert hashes(checkpoint.parent) == before
    assert result["stop_reason"] == "tool_limit" and result["valid"]
    assert result["accepted_count"] == 1
    assert result["coverage"] == state["result"]["coverage"]
    assert result["evaluation_provenance"]["api_calls"] == 0
    assert json.loads(checkpoint.read_text())["state"]["pending"] == state["pending"]
    suite = tmp_path / "derived" / result["run_id"] / "accepted_suite.json"
    assert json.loads(suite.read_text()) == state["suite"]
