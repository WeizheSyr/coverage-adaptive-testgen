"""Generation must fail explicitly when measurement coordinates change."""
import json
import sys

import pytest

from adaptive_testgen.generation.engine import GenerationRun, RunConfig
from adaptive_testgen.generation.models import ReplayModel
from adaptive_testgen.schema import Coverage, ExecutionResult, Target


@pytest.mark.asyncio
@pytest.mark.parametrize('stage', ['candidate', 'admission', 'final'])
async def test_changed_universe_is_never_admitted_or_reported(tmp_path, stage):
    root = tmp_path / 'sut'
    root.mkdir()
    (root / 'subject.py').write_text('def f():\n    return 1\n')
    code = 'from subject import f\ndef test_f():\n    assert f() == 1\n'
    run = GenerationRun(RunConfig(str(root), 'subject.py', python=sys.executable, max_rounds=1),
                        ReplayModel([code]), tmp_path / 'run')
    execute = run.execute
    calls = 0

    async def changed(tests, *, stable):
        nonlocal calls
        calls += 1
        result = await execute(tests, stable=stable)
        trigger = {'candidate': 1, 'admission': 2, 'final': 3}[stage]
        if calls == trigger:
            added = Target('subject.py', 999)
            result.coverage.universe.add(added)
            result.coverage.covered.add(added)
        return result

    run.execute = changed
    with pytest.raises(ValueError, match='Coverage universe changed'):
        await run.run()
    assert not (run.output / 'result.json').exists()
    evidence = list(run.output.glob('measurement-failure-*.json'))
    assert len(evidence) == 1
    record = json.loads(evidence[0].read_text())
    assert record['reason'] == 'coverage universe changed'
    state = json.loads((run.output / 'checkpoint.json').read_text())['state']
    assert sum(c['accepted'] for c in state['candidates']) == (1 if stage == 'final' else 0)


def test_coverage_free_failed_candidate_does_not_trigger_denominator_error(tmp_path):
    root = tmp_path / 'sut'
    root.mkdir()
    (root / 'subject.py').write_text('x = 1\n')
    run = GenerationRun(RunConfig(str(root), 'subject.py', python=sys.executable), ReplayModel([]), tmp_path / 'run')
    run.check_universe(ExecutionResult('syntax'), Coverage({Target('subject.py', 1)}), 'candidate')
