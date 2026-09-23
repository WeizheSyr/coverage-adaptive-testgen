"""Common prompt optimizations preserve coordinates and behavioral constants."""
import json
import sys

import tiktoken

from adaptive_testgen.context.dependencies import StaticDependencyProvider
from adaptive_testgen.context.targets import render_targets
from adaptive_testgen.evaluation.context_audit import reconstruct
from adaptive_testgen.generation.engine import GenerationRun, RunConfig
from adaptive_testgen.generation.models import ReplayModel
from adaptive_testgen.schema import Coverage, Target


def test_compact_coordinates_lossless_and_smaller():
    path = 'package/long_module_name.py'
    targets = {Target(path, line) for line in range(1, 50)} | {Target(path, 3, -1), Target(path, 3, 7)}
    text = render_targets(targets, path)
    payload = json.loads(text)
    decoded = {Target(payload['path'], line) for line in payload['lines']}
    decoded |= {Target(payload['path'], line, end) for line, end in payload['branches']}
    assert decoded == targets
    encoding = tiktoken.get_encoding('o200k_base')
    assert len(encoding.encode(text)) < len(encoding.encode(json.dumps(Coverage(targets).to_dict()['universe']))) / 3


def test_exclude_ast_docstrings_not_equal_behavioral_string_values(tmp_path):
    (tmp_path / 'm.py').write_text('def f():\n    "documentation only"\n    return "behavior"\n\ndef g():\n    "same"\n    return "same"\n')
    provider = StaticDependencyProvider(tmp_path)
    assert provider.lookup('m.py', 'f').constants == ["'behavior'"]
    assert provider.lookup('m.py', 'g').constants == ["'same'"]


def test_compact_prompt_reconstruction_matches_actual_engine(tmp_path):
    (tmp_path / 'm.py').write_text('def f(x):\n    if x:\n        return 1\n    return 0\n')
    run = GenerationRun(RunConfig(str(tmp_path), 'm.py', qualname='f', python=sys.executable), ReplayModel([]), tmp_path / 'run')
    coverage = Coverage({Target('m.py', 2, 3), Target('m.py', 2, 4), Target('m.py', 3)})
    messages, context = run.prompt(coverage)
    state = {'config': {'target_file': 'm.py', 'qualname': 'f'}, 'initial_coverage': coverage.to_dict(),
             'candidates': [], 'contexts': [context]}
    assert context['target_encoding'] == 'compact_v2'
    assert reconstruct(state)[0]['content'] == messages[1]['content']
