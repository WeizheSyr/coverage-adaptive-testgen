"""Original coordinate cues remain exact and common across source strategies."""
import json
import sys

import pytest

from adaptive_testgen.context.targets import render_targets, target_anchors
from adaptive_testgen.generation.engine import GenerationRun, RunConfig
from adaptive_testgen.generation.models import ReplayModel
from adaptive_testgen.schema import Coverage, Target


def test_anchors_preserve_original_lines_and_positive_destinations():
    source = '# comment\ndef f(x):\n    if x:\n        return "é"\n    return 0\n'
    targets = {Target('m.py', 3, 4), Target('m.py', 3, -2), Target('m.py', 5)}
    anchors = target_anchors(source, targets, 'm.py')
    assert anchors == {'3': '    if x:', '4': '        return "é"', '5': '    return 0'}
    value = json.loads(render_targets(targets, 'm.py', anchors=anchors))
    assert value['original_source_at_targets'] == anchors
    assert value['branches'] == [[3, -2], [3, 4]]
    with pytest.raises(ValueError, match='outside original'):
        target_anchors(source, {Target('m.py', 3, 50)}, 'm.py')
    with pytest.raises(ValueError, match='one original file'):
        target_anchors(source, {Target('other.py', 3)}, 'm.py')


def test_initial_unchanged_and_postgain_anchors_identical_across_arms(tmp_path):
    source = 'def f(x):\n    if x:\n        return 1\n    return 0\n'
    (tmp_path / 'm.py').write_text(source)
    universe = {Target('m.py', 2, 3), Target('m.py', 2, 4), Target('m.py', 3), Target('m.py', 4)}
    covered = {Target('m.py', 2, 4), Target('m.py', 4)}
    payloads = []
    for strategy in ('full', 'cfg', 'legacy_backward', 'adaptive'):
        run = GenerationRun(RunConfig(str(tmp_path), 'm.py', qualname='f', strategy=strategy,
                                      support_policy='shared_full', python=sys.executable),
                            ReplayModel([]), tmp_path / strategy)
        initial, initial_context = run.prompt(Coverage(universe))
        assert initial_context['target_encoding'] == 'compact_v2'
        assert 'original_source_at_targets' not in initial[1]['content']
        messages, context = run.prompt(Coverage(universe, covered))
        assert context['target_encoding'] == 'compact_v3_anchors'
        payload = json.loads(messages[1]['content'].split('Remaining original targets: ', 1)[1]
                             .split('\nModule/class support:', 1)[0])
        assert payload['original_source_at_targets'] == {'2': '    if x:', '3': '        return 1'}
        assert 'Omitted paths are unspecified' in messages[0]['content']
        payloads.append(payload)
    assert all(payload == payloads[0] for payload in payloads)
