"""Source-only intervention keeps guidance, admission and original coordinates."""
import ast
import json
from dataclasses import asdict
from hashlib import sha256

import pytest

from adaptive_testgen.evaluation.branch_size import measure_branch_size
from adaptive_testgen.generation.engine import GenerationRun, RunConfig, config_dict
from adaptive_testgen.generation.models import ReplayModel
from adaptive_testgen.schema import ContextView, Coverage, Target, stable_hash

SOURCE = ('# original module comment\nVALUE = 7\n\ndef f(x):\n'
          '    if x > 0:\n        return VALUE\n    if x == 0:\n        return 0\n    return -1\n\n'
          'def sibling():\n    return 99\n')
POS = 'from subject import f\ndef test_positive():\n    assert f(1) == 7\n'
NEG = 'from subject import f\ndef test_negative():\n    assert f(-1) == -1\n'


def make_run(tmp_path, presentation='prompt_only', replies=(), **kwargs):
    root = tmp_path/'sut'
    root.mkdir(exist_ok=True)
    (root/'subject.py').write_text(SOURCE)
    qualname = kwargs.pop('qualname', 'f')
    config = RunConfig(str(root), 'subject.py', qualname, strategy='adaptive', support_policy='shared_full',
                       criterion_policy='branch_focus', source_presentation=presentation, **kwargs)
    return GenerationRun(config, ReplayModel(list(replies)), tmp_path/presentation)


def without_source(messages):
    content = messages[1]['content']
    before, source_and_after = content.split('Source view:\n',1)
    _, after = source_and_after.rsplit('\nDependency summary:\n',1)
    return messages[0], before, after


@pytest.mark.parametrize('covered,requested', [
    (set(), None),
    ({Target('subject.py',5,6),Target('subject.py',6)}, {Target('subject.py',5,7)}),
    ({Target('subject.py',5,7),Target('subject.py',7)}, {Target('subject.py',5,6)}),
])
def test_same_state_only_source_component_changes_and_full_module_exposed(tmp_path,covered,requested):
    prompt_only = make_run(tmp_path)
    reconstruct = make_run(tmp_path,'reconstruct')
    universe = {Target('subject.py',5,6),Target('subject.py',5,7),Target('subject.py',6),Target('subject.py',7)}
    coverage = Coverage(universe, covered)
    messages, context = prompt_only.prompt(coverage, requested=requested)
    other_messages, other = reconstruct.prompt(coverage, requested=requested)
    assert without_source(messages) == without_source(other_messages)
    for name in ('active_target','target_encoding','target_anchors','dependencies'):
        assert context[name] == other[name]
    view = context['view']
    assert view['text'] == SOURCE and view['source_hash'] == sha256(SOURCE.encode()).hexdigest()
    assert view['retained_lines'] == view['metadata']['line_map'] == list(range(1,len(SOURCE.splitlines())+1))
    assert view['metadata']['source_scope'] == context['source_scope'] == 'module'
    assert view['metadata']['original_statement_lines'] == view['metadata']['retained_statement_lines']
    assert 'sibling' in view['text'] and not view['metadata']['proposal_used']
    # Exposed module branches are measured at module scope, not guidance-only f scope.
    size = measure_branch_size(SOURCE,None,ContextView(**view),universe,requested or coverage.missing,
                               path='subject.py',anchors=context['target_anchors'])
    assert size['source_and_anchors']['alternatives'] == size['original']['alternatives']
    assert coverage.universe == universe and coverage.covered == covered


def test_default_ids_and_explicit_policy_validation(tmp_path):
    run = make_run(tmp_path,'reconstruct')
    old = asdict(run.config)
    old.pop('source_presentation')
    old.pop('format_repair_policy')
    assert config_dict(run.config) == old and run.run_id == stable_hash(old)[:24]
    changed = make_run(tmp_path)
    assert changed.run_id != run.run_id
    for field,value in [('strategy','full'),('support_policy','native'),('source_presentation','bad')]:
        run = make_run(tmp_path)
        setattr(run.config,field,value)
        with pytest.raises(ValueError,match='source presentation|prompt_only'):
            run.config.validate()


@pytest.mark.asyncio
@pytest.mark.parametrize('qualname', [None, 'f'])
async def test_real_replay_same_suite_coverage_stop_and_resume(tmp_path, qualname):
    reconstructed = make_run(tmp_path,'reconstruct',[POS,POS,POS,NEG],max_rounds=4,qualname=qualname)
    intact = make_run(tmp_path,'prompt_only',[POS,POS,POS,NEG],max_rounds=4,qualname=qualname)
    old = await reconstructed.run()
    new = await intact.run()
    for key in ('valid','accepted_count','coverage','initial_coverage','stop_reason'):
        assert new[key] == old[key]
    original_suite = json.loads((reconstructed.output/'accepted_suite.json').read_text())
    intact_suite = json.loads((intact.output/'accepted_suite.json').read_text())
    assert original_suite == intact_suite
    state = json.loads((intact.output/'checkpoint.json').read_text())['state']
    assert 'criterion_rotation' in {c['reason'] for c in state['contexts']}
    assert all(c['view']['text'] == SOURCE for c in state['contexts'])
    assert all(c['source_scope'] == 'module' for c in state['contexts'])
    assert all(c['coverage_snapshot']['universe'] == new['initial_coverage']['universe'] for c in state['contexts'])
    resumed = make_run(tmp_path,'prompt_only',[],max_rounds=4,qualname=qualname)
    assert await resumed.run() == new and not resumed.model.requests
    assert (tmp_path/'sut/subject.py').read_text() == SOURCE
    assert len([n for n in ast.walk(ast.parse(SOURCE)) if isinstance(n,ast.FunctionDef)]) == 2
