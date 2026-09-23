import json
from dataclasses import asdict

import httpx
import pytest

from adaptive_testgen.generation.engine import GenerationRun, RunConfig, config_dict
from adaptive_testgen.generation.models import (
    OpenAIResponsesModel,
    ReplayModel,
    response_termination,
)
from adaptive_testgen.runtime.budget import BudgetLedger
from adaptive_testgen.schema import Coverage, ModelReply, Target, stable_hash

CODE = 'def test_complete_prefix():\n    assert True\n'
RAW = {'status': 'incomplete', 'incomplete_details': {'reason': 'max_output_tokens'}}


def make_run(tmp_path, monkeypatch, replies, **kwargs):
    root = tmp_path/'sut'
    root.mkdir(exist_ok=True)
    (root/'subject.py').write_text('def f():\n    return 1\n')
    run = GenerationRun(RunConfig(str(root), 'subject.py', format_repair_policy='compact_on_truncation',
                                   **kwargs), ReplayModel(replies), tmp_path/'run')
    monkeypatch.setattr(run.runner, 'probe', lambda _: Coverage({Target('subject.py', 2)}))
    async def forbidden(*args, **kwargs):
        pytest.fail('Incomplete response must never execute')
    monkeypatch.setattr(run, 'execute', forbidden)
    return run


def test_default_config_identity_and_unknown_policy(tmp_path):
    cfg = RunConfig(str(tmp_path), 'm.py')
    historical = asdict(cfg)
    historical.pop('format_repair_policy')
    historical.pop('source_presentation')
    historical.pop('criterion_policy')
    assert config_dict(cfg) == historical
    assert stable_hash(config_dict(cfg)) == stable_hash(historical)
    cfg.format_repair_policy = 'compact_on_truncation'
    assert stable_hash(config_dict(cfg)) != stable_hash(historical)
    cfg.format_repair_policy = 'bad'
    with pytest.raises(ValueError, match='format repair'):
        cfg.validate()


@pytest.mark.asyncio
async def test_parseable_truncated_text_and_tool_calls_never_execute_and_repairs_bounded(tmp_path, monkeypatch):
    reply = ModelReply(CODE, raw=RAW, tool_calls=[{'name': 'get_info', 'arguments': '{incomplete'}])
    run = make_run(tmp_path, monkeypatch, [reply]*3)
    result = await run.run()
    assert result['stop_reason'] == 'format_limit' and result['accepted_count'] == 0
    assert len(run.model.requests) == len(result['candidates']) == 3
    assert all(c['outcome'] == 'syntax' and c['response_termination']['incomplete_reason'] == 'max_output_tokens'
               for c in result['candidates'])
    assert 'one short, complete top-level pytest test function' in run.model.requests[1]['messages'][-1]['content']
    state = json.loads((run.output/'checkpoint.json').read_text())['state']
    assert state['tool_rounds'] == 0 and state['format_errors'] == 3
    assert not state['coverage']['covered'] and state['coverage']['universe'] == state['initial_coverage']['universe']


@pytest.mark.asyncio
async def test_completed_syntax_errors_keep_old_feedback(tmp_path, monkeypatch):
    run = make_run(tmp_path, monkeypatch, [ModelReply('not valid !', raw={'status': 'completed'})]*2,
                   max_format_repairs=1)
    await run.run()
    feedback = run.model.requests[1]['messages'][-1]['content']
    assert feedback.startswith('Formatting failure:') and feedback.endswith('Return complete pytest Python code.')
    assert 'token limit' not in feedback


@pytest.mark.asyncio
@pytest.mark.parametrize('reason', ['content_filter', None, 'unknown_future_reason'])
async def test_other_incomplete_termination_does_not_retry(tmp_path, monkeypatch, reason):
    run = make_run(tmp_path, monkeypatch, [ModelReply(CODE, raw={'status': 'incomplete',
                                    'incomplete_details': {'reason': reason}})])
    result = await run.run()
    assert result['stop_reason'] == 'provider_incomplete' and len(run.model.requests) == 1
    assert result['provider_failure']['code'] == reason


@pytest.mark.asyncio
async def test_pending_raw_metadata_survives_crash_without_repeating_model_call(tmp_path, monkeypatch):
    run = make_run(tmp_path, monkeypatch, [ModelReply(CODE, raw=RAW)], max_format_repairs=0)
    save = run.save
    def crash_after_pending(store, state):
        save(store, state)
        if state.get('pending'):
            raise RuntimeError('injected after durable response')
    monkeypatch.setattr(run, 'save', crash_after_pending)
    with pytest.raises(RuntimeError, match='durable response'):
        await run.run()
    saved = json.loads((run.output/'checkpoint.json').read_text())['state']
    assert saved['pending']['raw'] == RAW
    resumed = make_run(tmp_path, monkeypatch, [], max_format_repairs=0)
    result = await resumed.run()
    assert not resumed.model.requests and result['stop_reason'] == 'format_limit'
    assert result['candidates'][0]['response_termination'] == response_termination(RAW)


@pytest.mark.asyncio
async def test_actual_model_parser_and_durable_response_reuse_preserve_termination(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'offline-fixture')
    calls = []
    def respond(request):
        calls.append(request)
        return httpx.Response(200, json={**RAW, 'output': [{'type': 'message', 'content': [
            {'type': 'output_text', 'text': CODE}]}], 'usage': {'input_tokens': 10, 'output_tokens': 4}})
    ledger = BudgetLedger(tmp_path/'ledger.json', 1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        model = OpenAIResponsesModel(ledger, tmp_path/'calls', client=client)
        first = await model.generate([], run_id='fixture')
        restored = OpenAIResponsesModel(ledger, tmp_path/'calls', client=client)
        restored.recover('fixture')
        second = await restored.generate([], run_id='fixture')
    assert len(calls) == 1 and first.text == second.text == CODE
    assert response_termination(first.raw) == response_termination(second.raw) == response_termination(RAW)
    assert ledger.snapshot()['totals']['calls'] == 1


@pytest.mark.asyncio
async def test_default_generic_policy_retains_historical_incomplete_syntax_feedback(tmp_path, monkeypatch):
    run = make_run(tmp_path, monkeypatch, [ModelReply('not valid !', raw=RAW)]*2,
                   max_format_repairs=1)
    run.config.format_repair_policy = 'generic'
    # Reconstruct identity after selecting the historical policy.
    run.run_id = stable_hash(config_dict(run.config))[:24]
    result = await run.run()
    assert result['stop_reason'] == 'format_limit'
    assert 'response_termination' not in result['candidates'][0]
    assert run.model.requests[1]['messages'][-1]['content'].endswith('Return complete pytest Python code.')
    assert response_termination({}) == {'status': None, 'incomplete_reason': None}


@pytest.mark.asyncio
async def test_truncated_then_short_complete_test_admitted_with_stable_final(tmp_path):
    root = tmp_path/'sut'
    root.mkdir()
    source = 'def f(x):\n    if x > 0:\n        return 1\n    return -1\n'
    (root/'subject.py').write_text(source)
    replacement = 'from subject import f\ndef test_positive():\n    assert f(1) == 1\n'
    model = ReplayModel([ModelReply(CODE, raw=RAW),
                         ModelReply(replacement, raw={'status': 'completed'})])
    run = GenerationRun(RunConfig(str(root), 'subject.py', 'f', max_rounds=2,
                                   format_repair_policy='compact_on_truncation'), model, tmp_path/'run')
    result = await run.run()
    state = json.loads((run.output/'checkpoint.json').read_text())['state']
    assert [c['outcome'] for c in result['candidates']] == ['syntax', 'passed']
    assert result['accepted_count'] == 1 and result['valid']
    assert result['stop_reason'] == 'round_limit' and state['format_errors'] == 0
    accepted = result['candidates'][1]
    assert accepted['accepted'] and accepted['admission_code'] == replacement
    assert accepted['execution']['outcome'] == accepted['suite_replay']['outcome'] == 'passed'
    assert len(accepted['suite_replay']['details']['replay']) == 2
    assert result['final_execution']['outcome'] == 'passed'
    assert len(result['final_execution']['details']['replay']) == 2
    initial = Coverage.from_dict(result['initial_coverage'])
    final = Coverage.from_dict(result['coverage'])
    assert final.universe == initial.universe and final.covered and final.missing
    assert Target('subject.py', 4) in final.missing
    assert len(state['contexts']) == 2  # Initial goals plus remaining goals after accepted gain.
    assert [r['sampling'] for r in model.requests] == [False, True]
    assert (root/'subject.py').read_text() == source


@pytest.mark.asyncio
async def test_truncated_then_complete_failing_test_has_normal_execution_rejection(tmp_path):
    root = tmp_path/'sut'
    root.mkdir()
    source = 'def f():\n    return 1\n'
    (root/'subject.py').write_text(source)
    replacement = 'from subject import f\ndef test_wrong():\n    assert f() == 2\n'
    model = ReplayModel([ModelReply(CODE, raw=RAW),
                         ModelReply(replacement, raw={'status': 'completed'})])
    run = GenerationRun(RunConfig(str(root), 'subject.py', 'f', max_rounds=2,
                                   format_repair_policy='compact_on_truncation'), model, tmp_path/'run')
    result = await run.run()
    state = json.loads((run.output/'checkpoint.json').read_text())['state']
    assert [c['outcome'] for c in result['candidates']] == ['syntax', 'assertion']
    assert result['stop_reason'] == 'round_limit' and state['format_errors'] == 0
    assert result['accepted_count'] == 0 and not state['suite']
    failed = result['candidates'][1]
    assert failed['execution']['outcome'] == 'assertion' and failed['execution']['failed'] == 1
    assert not failed['accepted'] and not failed['salvage']['eligible']
    assert not result['coverage']['covered'] and result['final_execution'] is None
    assert result['coverage']['universe'] == result['initial_coverage']['universe']
    assert len(model.requests) == 2 and (root/'subject.py').read_text() == source
