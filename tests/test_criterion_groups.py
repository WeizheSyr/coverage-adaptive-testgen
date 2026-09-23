import json
import sys
from dataclasses import asdict

import pytest

from adaptive_testgen.context.criterion_groups import (
    choose_criterion,
    completed_attempt,
    criterion_key,
    initial_group_state,
)
from adaptive_testgen.evaluation.context_audit import reconstruct
from adaptive_testgen.generation.engine import GenerationRun, RunConfig, config_dict
from adaptive_testgen.generation.models import ModelReply, ReplayModel
from adaptive_testgen.schema import Coverage, Target, stable_hash

SOURCE = 'def f(x):\n    if x > 0:\n        return 1\n    if x == 0:\n        return 0\n    return -1\n'
POS = 'from subject import f\ndef test_positive():\n    assert f(1) == 1\n'
NEG = 'from subject import f\ndef test_negative():\n    assert f(-1) == -1\n'
ZERO = 'from subject import f\ndef test_zero():\n    assert f(0) == 0\n'


def make_run(tmp_path, replies, **kwargs):
    root = tmp_path / 'project'
    root.mkdir(exist_ok=True)
    (root / 'subject.py').write_text(SOURCE)
    config = RunConfig(str(root), 'subject.py', 'f', python=sys.executable,
                       criterion_policy='branch_focus', **kwargs)
    return GenerationRun(config, ReplayModel(replies), tmp_path / 'run')


def test_selection_opposing_edges_least_attempted_and_line_fallback():
    a, b, line = Target('m.py', 2, 3), Target('m.py', 2, 4), Target('m.py', 6)
    assert choose_criterion({a, b, line}, {}) == a
    assert choose_criterion({a, b, line}, {criterion_key(a): 1}) == b
    assert choose_criterion({line}, {}) == line
    assert choose_criterion({a}, {}, exclude=a) is None


def test_attempts_ignore_tools_and_formatting():
    state = initial_group_state()
    state['current'] = Target('m.py', 2, 3).to_dict()
    completed_attempt(state, accepted=False, executed=False)
    assert state['attempts'] == {} and state['consecutive_failures'] == 0
    completed_attempt(state, accepted=False, executed=True)
    assert sum(state['attempts'].values()) == state['consecutive_failures'] == 1


def test_default_identity_unchanged_and_invalid_policy_rejected(tmp_path):
    run = make_run(tmp_path, [])
    run.config.criterion_policy = 'all_remaining'
    old = asdict(run.config)
    old.pop('criterion_policy')
    old.pop('format_repair_policy')
    old.pop('source_presentation')
    assert config_dict(run.config) == old
    assert GenerationRun(run.config, ReplayModel([]), tmp_path/'other').run_id == stable_hash(old)[:24]
    run.config.criterion_policy = 'wrong'
    with pytest.raises(ValueError, match='criterion'):
        run.config.validate()


@pytest.mark.asyncio
async def test_rotation_archives_history_keeps_goals_and_incidental_gain(tmp_path):
    run = make_run(tmp_path, [POS, POS, POS, NEG, ZERO], max_rounds=5)
    result = await run.run()
    state = json.loads((run.output/'checkpoint.json').read_text())['state']
    assert result['valid'] and result['accepted_count'] == 3
    assert Coverage.from_dict(result['coverage']).rates() == {'line': 1.0, 'branch': 1.0}
    contexts = state['contexts']
    assert [c['reason'] for c in contexts] == ['initial', 'coverage_gain', 'criterion_rotation', 'coverage_gain', 'coverage_gain']
    assert len(contexts[0]['requested_targets']) > 1
    assert len(contexts[1]['requested_targets']) == len(contexts[2]['requested_targets']) == 1
    assert contexts[1]['requested_targets'] != contexts[2]['requested_targets']
    assert contexts[1]['coverage_snapshot'] == contexts[2]['coverage_snapshot']
    assert contexts[2]['generation_round'] == 3
    assert len(state['archived_sessions'][1]['messages']) > 2
    assert all(c['coverage_snapshot']['universe'] == state['initial_coverage']['universe'] for c in contexts)
    assert sum(state['criterion_groups']['attempts'].values()) == 4
    assert len(state['suite']) == 3
    # Compare every reconstructed context with durable message bytes, including
    # rotation without a coverage change and the final not-yet-sent context.
    rebuilt = reconstruct(state)
    archived = {session['context_index']: session['messages']
                for session in state['archived_sessions']}
    archived[len(contexts) - 1] = state['messages']
    assert len(rebuilt) == len(contexts) == len(archived)
    for index, context in enumerate(rebuilt):
        assert context['content'] == archived[index][1]['content']
    # Each actual ReplayModel request starts with the context valid at that
    # completed-candidate round; intervening feedback does not change its body.
    assert isinstance(run.model, ReplayModel)
    for round_id, request in enumerate(run.model.requests):
        index = max(i for i, context in enumerate(contexts)
                    if context['generation_round'] <= round_id)
        assert request['messages'][1]['content'] == rebuilt[index]['content']


@pytest.mark.asyncio
async def test_rotation_does_not_reset_global_stagnation_and_no_initial_rotation(tmp_path):
    run = make_run(tmp_path, [POS, POS, POS, POS], max_stagnation=3)
    result = await run.run()
    state = json.loads((run.output/'checkpoint.json').read_text())['state']
    assert result['stop_reason'] == 'stagnation'
    assert state['round'] == 4 and state['stagnation'] == 3
    assert sum(c['reason'] == 'criterion_rotation' for c in state['contexts']) == 1


@pytest.mark.asyncio
async def test_format_tool_turns_and_resume_do_not_double_count(tmp_path):
    tool = {'type': 'function_call', 'call_id': 'info', 'name': 'get_info',
            'arguments': '{"module":"subject","symbol":"f"}'}
    replies = [POS, ModelReply('', tool_calls=[tool]), 'not Python !!!', POS]
    run = make_run(tmp_path, replies, dependencies='demand', max_rounds=5)
    with pytest.raises(RuntimeError, match='Replay exhausted'):
        await run.run()
    before = json.loads((run.output/'checkpoint.json').read_text())['state']
    assert sum(before['criterion_groups']['attempts'].values()) == 1
    resumed = GenerationRun(run.config, ReplayModel([*replies, POS, NEG]), run.output)
    result = await resumed.run()
    after = json.loads((run.output/'checkpoint.json').read_text())['state']
    assert sum(after['criterion_groups']['attempts'].values()) == 3
    assert len(result['candidates']) == 5
    assert [c['reason'] for c in after['contexts']].count('criterion_rotation') == 1


@pytest.mark.asyncio
async def test_no_group_reset_before_first_gain(tmp_path):
    failing = 'def test_bad():\n    assert False\n'
    run = make_run(tmp_path, [failing, failing], max_stagnation=2)
    result = await run.run()
    state = json.loads((run.output/'checkpoint.json').read_text())['state']
    assert result['stop_reason'] == 'stagnation'
    assert len(state['contexts']) == 1 and state['contexts'][0]['reason'] == 'initial'
    assert state['archived_sessions'] == []
    assert state['criterion_groups'] == initial_group_state()


def test_branch_focus_rejects_retain_history(tmp_path):
    with pytest.raises(ValueError, match='branch_focus requires history=reset'):
        make_run(tmp_path, [], history='retain')
