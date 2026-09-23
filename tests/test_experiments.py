import asyncio
import json

import httpx
import pytest

from adaptive_testgen.generation.engine import GenerationRun, RunConfig
from adaptive_testgen.generation.experiments import (
    ModelTokenizer,
    calibrate_history_interventions,
    expand_matrix,
    history_interventions,
)
from adaptive_testgen.generation.models import OpenAIResponsesModel, ReplayModel
from adaptive_testgen.runtime.budget import BudgetLedger
from adaptive_testgen.schema import Coverage, ModelReply, stable_hash


def test_independent_factorial_matrix(tmp_path):
    (tmp_path / "m.py").write_text("def f(): return 1\n")
    base = RunConfig(str(tmp_path), "m.py", "f")
    variants = [
        {"strategy": strategy, "history": history}
        for strategy in ("full", "cfg")
        for history in ("retain", "reset")
    ]
    rows = expand_matrix(base, variants, repeats=3, budgets_usd=[0.1, 0.2])
    assert len(rows) == 24
    assert all(row["initial_tests"] is None for row in rows)
    assert {row["repeat"] for row in rows} == {0, 1, 2}


@pytest.fixture
def completed_retained_checkpoint(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    (root / "subject.py").write_text("def first():\n    return 1\ndef second():\n    return 2\n")
    config = RunConfig(str(root), "subject.py", history="retain", dependencies="demand", max_rounds=2)
    call = {"type": "function_call", "call_id": "real_call", "name": "get_info",
            "arguments": '{"module":"subject","symbol":"first"}'}
    model = ReplayModel([
        ModelReply("", tool_calls=[call]),
        "from subject import first\ndef test_first():\n    assert first() == 1\n",
        "from subject import second\ndef test_second():\n    assert second() == 2\n",
    ])
    result = asyncio.run(GenerationRun(config, model, tmp_path / "completed").run())
    assert not Coverage.from_dict(result["coverage"]).missing
    return tmp_path / "completed" / "checkpoint.json"


def test_completed_real_trace_forks_incomplete_prefix_and_matches_tokens(completed_retained_checkpoint):
    bundle = history_interventions(completed_retained_checkpoint, model_name="gpt-6-luna", encoding_name="o200k_base")
    assert bundle["derived_incomplete_prefix"] and bundle["fork_after_round"] == 0
    coverage = Coverage.from_dict(bundle["common_coverage"])
    assert coverage.covered and coverage.missing
    assert any(item.get("type") == "function_call" for item in bundle["historical_messages"])
    assert any(item.get("type") == "function_call_output" for item in bundle["historical_messages"])
    assert len({stable_hash(row["initial_tests"]) for row in bundle["runs"]}) == 1
    assert len(bundle["runs"][0]["initial_tests"]) == 1
    by_arm = {row["intervention"]: row for row in bundle["runs"]}
    assert not by_arm["clean"]["history_seed"]
    transcript = by_arm["history"]["history_seed"][0]["content"]
    assert json.loads(transcript) == bundle["historical_messages"]
    assert "def test_second" not in transcript
    tokenizer = ModelTokenizer("gpt-6-luna", "o200k_base")
    assert tokenizer.count(transcript) == tokenizer.count(by_arm["relevant"]["history_seed"][0]["content"])
    assert bundle["token_matching"]["backend_input_match"] == "unverified"
    assert not bundle["token_matching"]["causal_claim_ready"]
    assert "second@3" in bundle["relevant_source"]


def test_inadequate_reset_checkpoint_is_rejected(completed_retained_checkpoint):
    envelope = json.loads(completed_retained_checkpoint.read_text())
    envelope["state"]["messages"] = envelope["state"]["messages"][:2]
    envelope["sha256"] = stable_hash(envelope["state"])
    completed_retained_checkpoint.write_text(json.dumps(envelope))
    with pytest.raises(ValueError, match="retain"):
        history_interventions(completed_retained_checkpoint, model_name="gpt-6-luna", encoding_name="o200k_base")


def test_completed_single_gain_cannot_fork_empty_targets(completed_retained_checkpoint):
    envelope = json.loads(completed_retained_checkpoint.read_text())
    envelope["state"]["candidates"] = [envelope["state"]["candidates"][-1]]
    envelope["sha256"] = stable_hash(envelope["state"])
    completed_retained_checkpoint.write_text(json.dumps(envelope))
    with pytest.raises(ValueError, match="incomplete"):
        history_interventions(completed_retained_checkpoint, model_name="gpt-6-luna", encoding_name="o200k_base")


@pytest.mark.parametrize("text, count", [("source", 40), ("中文 αβγ\nreturn value\n" * 30, 17)])
def test_local_matching_records_padding_and_truncation(text, count):
    tokenizer = ModelTokenizer("gpt-6-luna", "o200k_base")
    matched, metadata = tokenizer.match(text, count)
    assert tokenizer.count(matched) == count
    assert metadata["padding_tokens"] > 0 or metadata["truncated"]
    assert "risk" in metadata


def test_unknown_model_requires_explicit_encoding():
    with pytest.raises(ValueError, match="explicit encoding"):
        ModelTokenizer("invented-tokenizer-with-no-mapping")


@pytest.mark.asyncio
@pytest.mark.parametrize("actual_inputs, status", [([101, 101], "observed_pair_equal"), ([101, 102], "not_equal_or_missing_usage")])
async def test_canonical_calibration_accounts_usage_without_claiming_causal_result(
    completed_retained_checkpoint, tmp_path, monkeypatch, actual_inputs, status
):
    bundle = history_interventions(completed_retained_checkpoint, model_name="gpt-6-luna", encoding_name="o200k_base")
    monkeypatch.setenv("OPENAI_API_KEY", "offline-calibration-canary")
    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={"output": [{"content": [{"type": "output_text", "text": "OK"}]}],
                                        "usage": {"input_tokens": actual_inputs[len(requests)-1], "output_tokens": 1}})

    ledger = BudgetLedger(tmp_path / "ledger.json", 1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        model = OpenAIResponsesModel(ledger, tmp_path / "audit", client=client, retries=0)
        calibrated = await calibrate_history_interventions(bundle, model)
    assert calibrated["backend_input_match"] == status
    assert not calibrated["causal_claim_ready"]
    assert calibrated["bundle_hash"] == stable_hash(bundle)
    assert requests[0]["input"][0] == requests[1]["input"][0]
    assert requests[0]["input"][-1] == requests[1]["input"][-1]
    assert ledger.snapshot()["totals"]["calls"] == 2
    assert ledger.snapshot()["totals"]["accounted_tokens"] == sum(actual_inputs) + 2


@pytest.mark.asyncio
async def test_all_prepared_arms_replay_identical_initial_suite_coverage(completed_retained_checkpoint, tmp_path):
    bundle = history_interventions(completed_retained_checkpoint, model_name="gpt-6-luna", encoding_name="o200k_base")
    reply = "from subject import second\ndef test_second():\n    assert second() == 2\n"
    for row in bundle["runs"]:
        result = await GenerationRun(RunConfig(**row), ReplayModel([reply]), tmp_path / row["intervention"]).run()
        assert result["initial_coverage"] == bundle["common_coverage"]
        assert stable_hash(result["config"]["initial_tests"]) == bundle["common_suite_hash"]
        assert result["valid"] and result["accepted_count"] == 1


def test_invalid_final_suite_cannot_be_a_fork_source(completed_retained_checkpoint):
    envelope = json.loads(completed_retained_checkpoint.read_text())
    envelope["state"]["result"]["valid"] = False
    envelope["sha256"] = stable_hash(envelope["state"])
    completed_retained_checkpoint.write_text(json.dumps(envelope))
    with pytest.raises(ValueError, match="Invalid final suite"):
        history_interventions(completed_retained_checkpoint, model_name="gpt-6-luna", encoding_name="o200k_base")
