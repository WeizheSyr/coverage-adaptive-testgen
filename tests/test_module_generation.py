"""Module-budget runs select callable prompt views while retaining module metrics."""
from __future__ import annotations

import json
import sys

import pytest

from adaptive_testgen.generation.engine import GenerationRun, RunConfig
from adaptive_testgen.generation.models import ReplayModel
from adaptive_testgen.schema import Coverage, Target

TWO_FUNCTIONS = (
    "def first(flag):\n"
    "    if flag:\n"
    "        return 1\n"
    "    return 0\n"
    "\n"
    "def second():\n"
    "    return 2\n"
)


def make_run(tmp_path, source=TWO_FUNCTIONS, **kwargs):
    root = tmp_path / "project"
    root.mkdir()
    (root / "subject.py").write_text(source)
    config = RunConfig(str(root), "subject.py", qualname=None, python=sys.executable, **kwargs)
    return GenerationRun(config, ReplayModel([]), tmp_path / "run")


@pytest.mark.asyncio
@pytest.mark.parametrize("strategy", ["full", "cfg", "dependency"])
async def test_module_active_callable_moves_after_gain_and_retains_shared_suite(tmp_path, strategy):
    run = make_run(tmp_path, strategy=strategy, max_rounds=2)
    first = "from subject import first\ndef test_first():\n    assert first(True) == 1\n    assert first(False) == 0\n"
    second = "from subject import second\ndef test_second():\n    assert second() == 2\n"
    model = ReplayModel([first, second])
    run.model = model
    result = await run.run()
    assert result["valid"] and result["stop_reason"] == "targets_complete"
    assert result["accepted_count"] == 2 and run.config.qualname is None
    assert result["config"]["qualname"] is None
    contexts = result["contexts"]
    assert [context["active_target"]["qualname"] for context in contexts[:2]] == ["first@1", "second@6"]
    assert "def second" not in contexts[0]["view"]["text"]
    assert "def first" not in contexts[1]["view"]["text"]
    assert contexts[1]["view"]["fallback_reason"] is None
    second_prompt = model.requests[1]["messages"][1]["content"]
    assert "Target: second@6" in second_prompt
    assert "\"line\": 7" in second_prompt
    assert "\"line\": 2" not in second_prompt
    coverage = Coverage.from_dict(result["coverage"])
    assert coverage.rates() == {"line": 1.0, "branch": 1.0}
    assert {Target("subject.py", 2, 3), Target("subject.py", 2, 4), Target("subject.py", 7)} <= coverage.covered
    assert len(json.loads((tmp_path / "run/accepted_suite.json").read_text())) == 2
    assert (run.root / "subject.py").read_text() == TWO_FUNCTIONS
    assert len({candidate["round"] for candidate in result["candidates"]}) == 2


def test_selector_counts_line_and_branch_targets_and_breaks_ties_by_source(tmp_path):
    run = make_run(tmp_path)
    first = {Target("subject.py", 2), Target("subject.py", 2, 3)}
    second = {Target("subject.py", 6), Target("subject.py", 7)}
    coverage = Coverage(first | second)
    for strategy in ("full", "cfg", "dependency", "llmlingua2"):
        run.config.strategy = strategy
        name, missing, selection = run.active_context_target(coverage)
        assert name == "first@1" and missing == first
        assert selection["remaining_targets"] == 2
        # Accepted coverage changes the ranking; global universe is not changed.
        next_name, next_missing, _ = run.active_context_target(Coverage(coverage.universe, first))
        assert next_name == "second@6" and next_missing == second
    assert coverage.universe == first | second and not coverage.covered


def test_outside_callable_targets_keep_explicit_module_fallback(tmp_path):
    source = "FLAG = False\n\ndef first():\n    return FLAG\n"
    run = make_run(tmp_path, source)
    outside = Target("subject.py", 1)
    inside = Target("subject.py", 4)
    name, missing, metadata = run.active_context_target(Coverage({outside, inside}))
    assert name is None and missing == {outside, inside}
    assert metadata["fallback_reason"] == "outside_callable_targets"
    messages, context = run.prompt(Coverage({outside, inside}))
    assert "Target: <module>" in messages[1]["content"]
    assert "FLAG = False" in context["view"]["text"]
    name, missing, _ = run.active_context_target(Coverage({outside, inside}, {outside}))
    assert name == "first@3" and missing == {inside}


def test_property_methods_disambiguated_and_nested_function_owned_by_outer(tmp_path):
    source = (
        "class Box:\n"
        "    @property\n"
        "    def value(self):\n"
        "        return 1\n"
        "    @value.setter\n"
        "    def value(self, new):\n"
        "        self.saved = new\n"
        "\n"
        "def outer():\n"
        "    def nested():\n"
        "        return 3\n"
        "    return nested()\n"
    )
    run = make_run(tmp_path, source)
    getter = Target("subject.py", 4)
    setter = Target("subject.py", 7)
    name, _, _ = run.active_context_target(Coverage({getter, setter}))
    assert name == "Box.value@3"
    _, context = run.prompt(Coverage({getter, setter}, {getter}))
    assert context["active_target"]["qualname"] == "Box.value@6"
    assert "self.saved = new" in context["view"]["text"]
    nested = Target("subject.py", 11)
    name, selected, _ = run.active_context_target(Coverage({nested}))
    assert name == "outer@9" and selected == {nested}


def test_module_import_name_respects_src_layout(tmp_path):
    root = tmp_path / "project"
    package = root / "src" / "sample"
    package.mkdir(parents=True)
    (package / "subject.py").write_text(TWO_FUNCTIONS)
    config = RunConfig(str(root), "src/sample/subject.py", python=sys.executable)
    run = GenerationRun(config, ReplayModel([]), tmp_path / "run")
    messages, _ = run.prompt(Coverage({Target("src/sample/subject.py", 7)}))
    assert "Module: sample.subject\nTarget: second@6" in messages[1]["content"]


@pytest.mark.parametrize("strategy", ["full", "cfg", "legacy_backward", "adaptive"])
def test_elimination_comparison_holds_support_and_dependencies_fixed(tmp_path, strategy):
    source = "UNUSED = 17\nUSED = 3\ndef choose(flag):\n    if flag:\n        return USED\n    return 0\n"
    run = make_run(tmp_path, source, strategy=strategy, support_policy="shared_full")
    coverage = Coverage({Target("subject.py", 5)})
    _, context = run.prompt(coverage)
    run.config.strategy = "full"
    _, reference = run.prompt(coverage)
    assert context["view"]["metadata"]["support_context"] == reference["view"]["metadata"]["support_context"]
    assert "UNUSED = 17" in context["view"]["metadata"]["support_context"]
    assert context["dependencies"] == reference["dependencies"]
    assert context["active_target"] == reference["active_target"]
    assert (run.root / "subject.py").read_text() == source
