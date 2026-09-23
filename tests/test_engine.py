import json
import sys

import pytest

from adaptive_testgen.generation.engine import GenerationRun, RunConfig
from adaptive_testgen.generation.models import ReplayModel
from adaptive_testgen.schema import Coverage, ModelReply


@pytest.fixture
def subject(tmp_path):
    project = tmp_path / "sut"
    project.mkdir()
    (project / "subject.py").write_text(
        "def classify(x):\n    if x > 0:\n        return 'positive'\n    return 'other'\n"
    )
    return project


POSITIVE = (
    "from subject import classify\ndef test_positive():\n    assert classify(1) == 'positive'"
)
NEGATIVE = "from subject import classify\ndef test_negative():\n    assert classify(0) == 'other'"


@pytest.mark.asyncio
@pytest.mark.parametrize("history", ["reset", "retain"])
async def test_original_suite_and_session_trace(subject, tmp_path, history):
    config = RunConfig(
        str(subject), "subject.py", "classify", history=history, python=sys.executable
    )
    model = ReplayModel([POSITIVE, NEGATIVE])
    result = await GenerationRun(config, model, tmp_path / "run").run()
    assert result["valid"] and result["accepted_count"] == 2
    assert Coverage.from_dict(result["coverage"]).rates() == {"line": 1.0, "branch": 1.0}
    assert result["stop_reason"] == "targets_complete"
    assert len(model.requests[1]["messages"]) == (2 if history == "reset" else 4)
    assert len(json.loads((tmp_path / "run/accepted_suite.json").read_text())) == 2
    assert (subject / "subject.py").read_text().endswith("    return 'other'\n")


@pytest.mark.asyncio
async def test_failed_coverage_never_accepted_and_format_repair(subject, tmp_path):
    config = RunConfig(str(subject), "subject.py", "classify", python=sys.executable, max_rounds=4)
    failing = "from subject import classify\ndef test_bad():\n    classify(0)\n    assert False"
    model = ReplayModel(["not Python !!", failing, POSITIVE, NEGATIVE])
    result = await GenerationRun(config, model, tmp_path / "run").run()
    assert [c["outcome"] for c in result["candidates"]] == [
        "syntax",
        "assertion",
        "passed",
        "passed",
    ]
    assert result["accepted_count"] == 2
    assert model.requests[1]["sampling"]
    assert not model.requests[2]["sampling"]


@pytest.mark.asyncio
async def test_resume_completed_candidate_and_reject_source_drift(subject, tmp_path):
    config = RunConfig(str(subject), "subject.py", "classify", python=sys.executable)
    output = tmp_path / "run"
    with pytest.raises(RuntimeError, match="Replay exhausted"):
        await GenerationRun(config, ReplayModel([POSITIVE]), output).run()
    result = await GenerationRun(config, ReplayModel([POSITIVE, NEGATIVE]), output).run()
    assert result["accepted_count"] == 2 and len(result["candidates"]) == 2
    (subject / "subject.py").write_text((subject / "subject.py").read_text() + "# changed\n")
    with pytest.raises(ValueError, match="changed"):
        await GenerationRun(config, ReplayModel([]), output).run()


@pytest.mark.asyncio
async def test_demand_tools_preserve_explicit_call_outputs(subject, tmp_path):
    config = RunConfig(
        str(subject), "subject.py", "classify", dependencies="demand", python=sys.executable
    )
    call = {
        "type": "function_call",
        "call_id": "c1",
        "name": "get_info",
        "arguments": '{"module":"subject","symbol":"classify"}',
    }
    model = ReplayModel([ModelReply("", tool_calls=[call]), POSITIVE, NEGATIVE])
    result = await GenerationRun(config, model, tmp_path / "run").run()
    assert result["accepted_count"] == 2
    assert model.requests[1]["messages"][-1]["type"] == "function_call_output"
    assert "source_hash" in model.requests[1]["messages"][-1]["output"]


@pytest.mark.asyncio
async def test_last_round_and_missing_exports_recovered(subject, tmp_path):
    config = RunConfig(str(subject), "subject.py", "classify", python=sys.executable, max_rounds=2)
    output = tmp_path / "run"
    result = await GenerationRun(config, ReplayModel([POSITIVE, NEGATIVE]), output).run()
    assert result["stop_reason"] == "targets_complete"
    (output / "result.json").unlink()
    (output / "accepted_suite.json").unlink()
    resumed = await GenerationRun(config, ReplayModel([]), output).run()
    assert resumed == result
    assert (output / "result.json").exists() and (output / "accepted_suite.json").exists()


@pytest.mark.asyncio
async def test_initialization_consumes_wall_budget(subject, tmp_path, monkeypatch):
    import time

    config = RunConfig(
        str(subject), "subject.py", "classify", python=sys.executable, wall_seconds=0.02
    )
    model = ReplayModel([POSITIVE])
    run = GenerationRun(config, model, tmp_path / "init-budget")
    original = run.prompt

    def delayed(coverage):
        time.sleep(0.03)
        return original(coverage)

    monkeypatch.setattr(run, "prompt", delayed)
    result = await run.run()
    assert result["stop_reason"] == "wall_budget"
    assert result["initialization_seconds"] >= 0.03
    assert result["wall_seconds"] >= result["initialization_seconds"]
    assert model.index == 0


@pytest.mark.asyncio
async def test_provider_rejection_preserves_verified_partial_suite(subject, tmp_path):
    from adaptive_testgen.generation.models import ProviderFailure

    class RejectAfterGain(ReplayModel):
        async def generate(self, messages, **kwargs):
            if self.index:
                raise ProviderFailure(400, "offline-request", "invalid_prompt")
            return await super().generate(messages, **kwargs)

    config = RunConfig(str(subject), "subject.py", "classify", python=sys.executable)
    result = await GenerationRun(config, RejectAfterGain([POSITIVE]), tmp_path / "rejection").run()
    assert result["stop_reason"] == "prompt_rejected"
    assert result["valid"] and result["accepted_count"] == 1
    assert result["coverage"]["covered"]
    assert result["provider_failure"]["request_id"] == "offline-request"
