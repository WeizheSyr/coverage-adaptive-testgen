import pytest

from adaptive_testgen.baselines.coverup import Broker
from adaptive_testgen.baselines.coverup_transport import chat_response, responses_input
from adaptive_testgen.generation.models import ReplayModel
from adaptive_testgen.runtime.budget import BudgetExhausted
from adaptive_testgen.schema import ModelReply, Usage


def test_tool_envelope_conversion_preserves_content_arguments_ids():
    request = {'model': 'openai/gpt-6-luna', 'messages': [
        {'role': 'system', 'content': 'Exact original instructions'},
        {'role': 'assistant', 'content': '', 'tool_calls': [
            {'id': 'call-1', 'type': 'function', 'function': {'name': 'get_info', 'arguments': '{"name":"f"}'}}]},
        {'role': 'tool', 'tool_call_id': 'call-1', 'content': 'def f(x): return x'}],
        'tools': [{'type': 'function', 'function': {'name': 'get_info', 'parameters': {'type': 'object'}}}]}
    messages, tools = responses_input(request)
    assert messages[1] == {'type': 'function_call', 'call_id': 'call-1', 'name': 'get_info', 'arguments': '{"name":"f"}'}
    assert messages[2]['output'] == 'def f(x): return x'
    assert tools[0]['name'] == 'get_info'
    reply = ModelReply('', Usage(10, 2), [{'call_id': 'call-2', 'name': 'get_info', 'arguments': '{"name":"C"}'}])
    chat = chat_response(reply)
    assert chat['choices'][0]['finish_reason'] == 'tool_calls'
    assert chat['choices'][0]['message']['tool_calls'][0]['id'] == 'call-2'
    assert chat['usage']['total_tokens'] == 12


@pytest.mark.asyncio
async def test_broker_records_calls_and_disallows_model_or_sampling_changes():
    replay = ReplayModel(['```python\ndef test_f(): pass\n```'])
    broker = Broker(replay, 'coverup-run')
    response = await broker.request({'model': 'openai/gpt-6-luna', 'temperature': 0,
                                     'messages': [{'role': 'user', 'content': 'native prompt'}]})
    assert response['choices'][0]['finish_reason'] == 'stop'
    assert replay.requests[0]['run_id'] == 'coverup-run'
    assert replay.requests[0]['purpose'] == 'coverup_generation:0'
    with pytest.raises(ValueError):
        await broker.request({'model': 'gpt-4o', 'messages': []})
    with pytest.raises(ValueError):
        await broker.request({'model': 'openai/gpt-6-luna', 'temperature': 1, 'messages': []})


@pytest.mark.asyncio
async def test_budget_exception_is_terminal_not_infinite_retry():
    class Exhausted:
        calls = 0
        async def generate(self, *args, **kwargs):
            self.calls += 1
            raise BudgetExhausted('stop')
    model = Exhausted()
    broker = Broker(model, 'coverup-run')
    with pytest.raises(BudgetExhausted):
        await broker.request({'model': 'openai/gpt-6-luna', 'messages': []})
    assert model.calls == 1
    assert broker.calls[0]['error_type'] == 'BudgetExhausted'


@pytest.mark.asyncio
async def test_broker_stop_cancels_and_drains_pending_model():
    import asyncio
    class Blocking:
        async def generate(self, *args, **kwargs):
            await asyncio.Event().wait()
    broker = Broker(Blocking(), 'coverup-run')
    task = asyncio.create_task(broker.request({'model': 'openai/gpt-6-luna', 'messages': []}))
    await asyncio.sleep(0)
    assert broker.pending
    await broker.stop()
    assert task.cancelled()
    assert not broker.pending
    assert broker.calls[0]['error_type'] == 'CancelledError'


def test_native_repair_history_allows_null_tool_calls():
    history = [{'role': 'assistant', 'content': '```python\nassert False\n```',
                'tool_calls': None, 'function_call': None},
               {'role': 'user', 'content': 'Executing the test yields an error; correct it.'}]
    messages, tools = responses_input({'messages': history})
    assert messages == [{'role': 'assistant', 'content': history[0]['content']}, history[1]]
    assert tools == []


@pytest.mark.asyncio
async def test_validation_failure_is_recorded_without_model_call():
    replay = ReplayModel([])
    broker = Broker(replay, 'validation')
    with pytest.raises(ValueError):
        await broker.request({'model': 'wrong-model', 'messages': []})
    assert broker.calls[0]['failure_stage'] == 'validation'
    assert broker.calls[0]['error_type'] == 'ValueError'
    assert not replay.requests


@pytest.mark.asyncio
async def test_identical_native_requests_in_accumulating_passes_are_fresh(tmp_path, monkeypatch):
    import httpx

    from adaptive_testgen.generation.models import OpenAIResponsesModel
    from adaptive_testgen.runtime.budget import BudgetLedger

    monkeypatch.setenv('OPENAI_API_KEY', 'offline-fake')
    calls = []
    def respond(request):
        calls.append(request)
        return httpx.Response(200, json={
            'output': [{'content': [{'type': 'output_text', 'text': f'reply-{len(calls)}'}]}],
            'usage': {'input_tokens': 10, 'output_tokens': 3}})
    ledger = BudgetLedger(tmp_path / 'ledger.json', 1)
    ledger.configure_run('native-run', max_usd=1, max_tokens=10000, max_calls=3, wall_seconds=60)
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        model = OpenAIResponsesModel(ledger, tmp_path / 'calls', client=client)
        broker = Broker(model, 'native-run')
        request = {'model': 'openai/gpt-6-luna', 'temperature': 0,
                   'messages': [{'role': 'user', 'content': 'same uncovered segment'}]}
        first = await broker.request(request)
        second = await broker.request(request)
    assert [r['choices'][0]['message']['content'] for r in (first, second)] == ['reply-1', 'reply-2']
    assert len(calls) == 2
    rows = list(ledger.snapshot()['requests'].values())
    assert {r['run_id'] for r in rows} == {'native-run'}
    assert {r['purpose'] for r in rows} == {'coverup_generation:0', 'coverup_generation:1'}
