"""Admission keeps raw failures distinct from stable, passing test subsets."""
import json
import sys

import pytest

from adaptive_testgen.evaluation.report import _validity
from adaptive_testgen.generation.engine import GenerationRun, RunConfig
from adaptive_testgen.generation.models import ReplayModel
from adaptive_testgen.schema import Coverage


@pytest.mark.asyncio
async def test_mixed_candidate_admits_only_replayed_subset_and_retains_raw_failure(tmp_path):
    project = tmp_path / "sut"
    project.mkdir()
    (project / "subject.py").write_text(
        "def classify(x):\n    if x > 0:\n        return 'positive'\n    return 'other'\n"
    )
    code = '''from subject import classify

def check(x, expected):
    assert classify(x) == expected

def test_positive():
    check(1, 'positive')

def test_negative():
    check(0, 'other')

def test_bad():
    assert classify(1) == 'wrong'
'''
    config = RunConfig(str(project), "subject.py", "classify", python=sys.executable)
    output = tmp_path / "run"
    result = await GenerationRun(config, ReplayModel([code]), output).run()
    assert result["valid"] and result["accepted_count"] == 1
    assert result["stop_reason"] == "targets_complete"
    assert Coverage.from_dict(result["coverage"]).rates() == {"line": 1.0, "branch": 1.0}
    candidate = result["candidates"][0]
    assert candidate["outcome"] == "assertion"
    assert candidate["code"] == code
    assert candidate["execution"]["failed"] == 1
    assert candidate["admission_policy"] == "passing_test_subset_v1"
    assert candidate["salvage_execution"]["outcome"] == "passed"
    assert candidate["suite_replay"]["outcome"] == "passed"
    assert result["final_execution"]["outcome"] == "passed"
    suite = json.loads((output / "accepted_suite.json").read_text())
    selected = suite[candidate["filename"]]
    assert selected == candidate["admission_code"]
    assert "def test_bad" not in selected
    assert "def check" in selected
    assert "def test_positive" in selected and "def test_negative" in selected
    validity = _validity(result["candidates"])
    assert validity["candidate_execution_validity"] == 0
    assert validity["salvage_attempts"] == 1
    assert validity["admitted_salvaged_candidates"] == 1
    # Completed recovery must reuse the verified admitted artifact without a model call.
    resumed = await GenerationRun(config, ReplayModel([]), output).run()
    assert resumed == result


@pytest.mark.asyncio
async def test_subset_that_depended_on_removed_test_is_not_admitted(tmp_path):
    project = tmp_path / "sut"
    project.mkdir()
    (project / "subject.py").write_text("def value():\n    return 7\n")
    code = '''from subject import value
state = {}

def test_bad():
    state['ready'] = True
    assert False

def test_apparently_good():
    assert state.get('ready') is True
    assert value() == 7
'''
    config = RunConfig(str(project), "subject.py", python=sys.executable, max_rounds=1)
    result = await GenerationRun(config, ReplayModel([code]), tmp_path / "run").run()
    candidate = result["candidates"][0]
    assert candidate["execution"]["passed"] == 1
    assert candidate["salvage"]["eligible"]
    assert candidate["salvage_execution"]["outcome"] == "assertion"
    assert not candidate["accepted"] and result["accepted_count"] == 0
    assert not Coverage.from_dict(result["coverage"]).covered
    assert "suite_replay" not in candidate


def test_retained_history_after_subset_admission_is_refinement():
    summary = _validity([
        {"round": 0, "session": 0, "outcome": "assertion", "accepted": True,
         "admission_policy": "passing_test_subset_v1"},
        {"round": 1, "session": 0, "outcome": "passed", "accepted": True},
    ])
    assert summary["by_stage"]["refinement"]["count"] == 1
    assert "runtime_repair" not in summary["by_stage"]
    assert summary["candidate_execution_validity"] == 0.5


def test_teardown_failure_does_not_count_as_execution_valid_test(tmp_path):
    from adaptive_testgen.execution import Runner

    project = tmp_path / "sut"
    project.mkdir()
    (project / "subject.py").write_text("def value():\n    return 7\n")
    code = '''import pytest
from subject import value
@pytest.fixture
def bad_teardown():
    yield 1
    assert False

def test_call_passes(bad_teardown):
    assert value() == 7
'''
    result = Runner(project, sys.executable, 30).run(
        {"test_example.py": code}, target_files=["subject.py"]
    )
    assert result.outcome == "assertion"
    assert result.passed == 0 and result.failed == 1
    assert not result.coverage.covered
