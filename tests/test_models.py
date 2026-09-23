import httpx
import pytest

from adaptive_testgen.generation.models import OpenAIResponsesModel
from adaptive_testgen.runtime.budget import BudgetLedger


@pytest.mark.asyncio
async def test_http_retry_preserves_unknown_cost_and_actual_request(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-offline-test")
    requests = []

    def respond(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(429, json={"error": "limit"})
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "output": [{"type": "message", "content": [{"type": "output_text", "text": "OK"}]}],
                "usage": {"input_tokens": 10, "output_tokens": 3},
            },
        )

    ledger = BudgetLedger(tmp_path / "budget.json", 1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        model = OpenAIResponsesModel(ledger, tmp_path / "calls", client=client)
        reply = await model.generate([{"role": "user", "content": "hello"}], run_id="run")
    assert reply.text == "OK"
    assert ledger.snapshot()["totals"]["unknown_calls"] == 1
    assert len(requests) == 2
    assert all(
        "fake-offline-test" not in p.read_text() for p in (tmp_path / "calls").glob("*.json")
    )


@pytest.mark.asyncio
async def test_received_response_reused_after_crash_window(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-offline-test")
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(
            200,
            json={
                "output": [{"content": [{"type": "output_text", "text": "OK"}]}],
                "usage": {"input_tokens": 10, "output_tokens": 3},
            },
        )

    ledger = BudgetLedger(tmp_path / "budget.json", 1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        model = OpenAIResponsesModel(ledger, tmp_path / "calls", client=client)
        messages = [{"role": "user", "content": "hello"}]
        first = await model.generate(messages, run_id="same-logical-run")
        restored = OpenAIResponsesModel(ledger, tmp_path / "calls", client=client)
        restored.recover("same-logical-run")
        second = await restored.generate(messages, run_id="same-logical-run")
    assert first.text == second.text == "OK"
    assert len(calls) == ledger.snapshot()["totals"]["calls"] == 1


@pytest.mark.asyncio
async def test_terminal_rejection_is_not_resent_on_resume(tmp_path, monkeypatch):
    from adaptive_testgen.generation.models import ProviderFailure

    monkeypatch.setenv("OPENAI_API_KEY", "fake-offline-test")
    calls = []

    def reject(request):
        calls.append(request)
        return httpx.Response(400, json={"error": {"code": "invalid_prompt"}})

    ledger = BudgetLedger(tmp_path / "budget.json", 1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(reject)) as client:
        model = OpenAIResponsesModel(ledger, tmp_path / "calls", client=client)
        for _ in range(2):
            with pytest.raises(ProviderFailure) as caught:
                await model.generate([{"role": "user", "content": "test"}], run_id="rejected")
            assert caught.value.code == "invalid_prompt"
    assert len(calls) == 1
    assert ledger.snapshot()["totals"]["unknown_calls"] == 1
