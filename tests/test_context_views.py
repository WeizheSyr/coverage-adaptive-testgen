import ast

import pytest

from adaptive_testgen.context import StaticDependencyProvider, build_context
from adaptive_testgen.schema import Target

SOURCE = """def choose(x):
    before = 1
    if x:
        y = 2
    else:
        y = 3
    return y
"""


def view(source=SOURCE, line=4, strategy="cfg", name="choose", end=None):
    return build_context(source, name, {Target("sample.py", line, end)}, strategy)


def test_directional_cfg_does_not_flood_sibling():
    result = view()
    assert 4 in result.retained_lines
    assert 6 not in result.retained_lines
    assert 3 in result.retained_lines and 7 in result.retained_lines
    assert result.metadata["line_map"][0] == 1
    assert "omitted" in result.text
    assert result.fallback_reason is None


def test_dependency_keeps_all_may_definitions_and_removes_unused_assignment():
    result = view(line=7, strategy="dependency")
    assert {3, 4, 6, 7} <= set(result.retained_lines)
    assert 2 not in result.retained_lines


def test_original_source_and_branches_stable():
    a = view(end=4, line=3)
    b = view(line=6)
    assert a.source_hash == b.source_hash
    assert 3 in a.retained_lines
    assert SOURCE.splitlines()[3] in a.text
    assert a.metadata["resolved_targets"][0]["end"] == 4


@pytest.mark.parametrize(
    "source,reason",
    [
        ("def f(x):\n    try:\n        return x\n    finally:\n        print(x)\n", "Try"),
        ("def f(x):\n    with x:\n        return 1\n", "With"),
        ("async def f(x):\n    return await x\n", "async"),
        ("@deco\ndef f(x):\n    return x\n", "decorators"),
    ],
)
def test_explicit_conservative_fallback(source, reason):
    result = view(source, 3, name="f")
    assert reason in result.fallback_reason
    assert result.text == source


def test_loop_and_early_return():
    source = "def f(xs):\n    for x in xs:\n        if x:\n            return x\n    return None\n"
    result = view(source, 4, name="f")
    assert {2, 3, 4} <= set(result.retained_lines)
    assert result.fallback_reason is None


def test_multiline_shortcircuit_and_class_selection():
    source = "class C:\n    def f(self, x):\n        if (x and\n                x > 1):\n            return x\n        return 0\n"
    result = view(source, 4, name="C.f")
    assert {2, 3, 4, 5, 6} <= set(result.retained_lines)
    assert result.metadata["resolved_targets"][0]["statement"] == 3
    ast.parse(source)


def test_unknown_target_and_wrong_file():
    with pytest.raises(ValueError):
        view(name="missing")
    result = build_context(SOURCE, "choose", {Target("wrong.py", 4)}, "cfg", path="sample.py")
    assert "unresolved" in result.fallback_reason
    assert result.text == SOURCE


def test_dependency_lookup_prefetch_demand_and_missing(tmp_path):
    (tmp_path / "dep.py").write_text(
        'LIMIT = 3\ndef helper(x):\n    if x < 0:\n        raise ValueError("negative")\n    return x + LIMIT\n'
    )
    (tmp_path / "main.py").write_text(
        "from dep import helper\nfrom unavailable import unknown\ndef f(x):\n    return helper(x) + unknown(x)\n"
    )
    provider = StaticDependencyProvider(tmp_path)
    result = provider.provide("main.py", "f")
    assert result.records[0].signature == "helper(x)"
    assert result.records[0].raises == ["ValueError('negative')"]
    assert result.missing[0]["symbol"] == "unknown"
    assert len(provider.provide("main.py", "f", "demand").records) == 0
    demand = provider.provide("main.py", "f", "demand", (("dep", "LIMIT"),))
    assert demand.records[0].constants == ["3"]
    assert demand.records[0].source_hash == result.records[0].source_hash
    with pytest.raises(ValueError):
        provider.lookup("../outside.py", "f")


def test_loop_break_continue_else_edges():
    source = (
        "def f(xs):\n    for x in xs:\n        if x < 0:\n"
        "            continue\n        if x == 0:\n            break\n"
        "    else:\n        return 1\n    return 0\n"
    )
    result = view(source, 6, name="f")
    edges = result.metadata["cfg_edges"]
    assert (4, 2) in edges
    assert (6, 9) in edges
    assert (2, 8) in edges
    assert (6, 8) not in edges


def test_raise_terminates_cfg_path():
    source = "def f(x):\n    if x < 0:\n        raise ValueError(x)\n    return x\n"
    result = view(source, 3, name="f")
    assert (3, 4) not in result.metadata["cfg_edges"]
    assert 4 not in result.retained_lines


def test_state_aliases_and_augmented_assignments_are_conservative():
    source = (
        "def f(box, x):\n    a = box\n    x = 2\n    x += 1\n"
        "    a.value = x\n    return box.value\n"
    )
    result = view(source, 6, strategy="dependency", name="f")
    assert {2, 3, 4, 5, 6} <= set(result.retained_lines)


def test_relative_import_alias_and_hybrid_dedup(tmp_path):
    package = tmp_path / "pkg"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "dep.py").write_text("def helper(x):\n    return x + 1\n")
    (package / "main.py").write_text("from .dep import helper as h\ndef f(x):\n    return h(x)\n")
    result = StaticDependencyProvider(tmp_path).provide(
        "pkg.main", "f", "hybrid", (("pkg.dep", "helper"),)
    )
    assert len(result.records) == 1
    assert not result.missing
    assert '"source":' not in result.text


def test_branch_exit_target_retains_decision_not_fake_line():
    source = "def f(x):\n    if x:\n        x += 1\n"
    result = view(source, 2, name="f", end=0)
    assert result.fallback_reason is None
    assert 2 in result.retained_lines
    assert 0 not in result.retained_lines
    assert result.metadata["resolved_targets"][0]["destination_kind"] == "exit"


def test_class_method_support_context_has_imports_initializer_and_class_state():
    source = (
        "from decimal import Decimal\nLIMIT = 3\nclass Account:\n"
        "    factor = 2\n    def __init__(self, balance):\n"
        "        self.balance = Decimal(balance)\n    def total(self):\n"
        "        return self.balance * self.factor + LIMIT\n"
    )
    result = view(source, 8, name="Account.total")
    support = result.metadata["support_context"]
    assert "from decimal import Decimal" in support
    assert "class Account:" in support
    assert "self.balance = Decimal(balance)" in support
    assert "factor = 2" in support
    assert "LIMIT = 3" in support
    assert "def total" not in support
    assert result.metadata["support_line_map"] == [1, 2, 3, 4, 5, 6]
    assert result.metadata["line_map"] == [7, 8]


def test_duplicate_qualified_definitions_require_original_line():
    import ast

    import pytest

    from adaptive_testgen.analysis.source import select_target

    source = "class C:\n    @property\n    def x(self): return 1\n    @x.setter\n    def x(self, value): self._x = value\n"
    tree = ast.parse(source)
    with pytest.raises(ValueError, match="Ambiguous"):
        select_target(tree, "C.x")
    assert select_target(tree, "C.x@3").lineno == 3
    assert select_target(tree, "C.x@4").lineno == 5
