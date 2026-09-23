"""Handwritten coverage criteria exercise reduction without model/test-outcome oracles."""
import ast
from hashlib import sha256

import pytest

from adaptive_testgen.context.adaptive import build_adaptive_context
from adaptive_testgen.context.views import build_context
from adaptive_testgen.schema import Target


def context(source, criterion, *, name="f", end=None):
    return build_adaptive_context(source, name, {Target("fixture.py", criterion, end)}, path="fixture.py")


def check_maps(source, view):
    original = source.splitlines()
    for text, mapping in [(view.text, view.metadata["line_map"]),
                          (view.metadata["support_context"], view.metadata["support_line_map"])]:
        assert len(text.splitlines()) == len(mapping)
        for line, number in zip(text.splitlines(), mapping, strict=True):
            if number is not None:
                assert line == original[number - 1]
            else:
                assert line.startswith("# ")
    assert view.source_hash == sha256(source.encode()).hexdigest()
    assert set(view.metadata["retained_statement_lines"]) <= set(view.metadata["original_statement_lines"])


def test_removes_nonreaching_sibling_and_aftertarget_call_keeps_output():
    source = ("def f(x):\n    if x < 0:\n        print('negative')\n        return -1\n"
              "    y = x + 1\n    print('after criterion')\n    return y\n")
    view = context(source, 5)
    assert view.fallback_reason is None
    assert set(view.retained_lines) == {1, 2, 5, 7}
    assert "return y" in view.text
    assert "omitted L3-4" in view.text
    check_maps(source, view)
    assert context(source, 5).text == view.text


@pytest.mark.parametrize("opaque", ["values = [n * n for n in xs]", "values = list(map(lambda n: n + 1, xs))"])
def test_comprehension_and_lambda_are_local_atomic_statements(opaque):
    source = (f"def f(xs):\n    if not xs:\n        return []\n    {opaque}\n"
              "    print('after')\n    return values\n")
    view = context(source, 4)
    assert view.fallback_reason is None
    assert 4 in view.retained_lines and 3 not in view.retained_lines and 5 not in view.retained_lines
    assert view.metadata["opaque_regions"][0]["retained"]
    old = build_context(source, "f", {Target("fixture.py", 4)}, "cfg", path="fixture.py")
    assert old.fallback_reason and len(view.retained_lines) < len(old.retained_lines)
    check_maps(source, view)


@pytest.mark.parametrize("region", [
    "    try:\n        value = int(x)\n    except ValueError:\n        value = 0\n    finally:\n        cleanup()\n",
    "    with resource(x) as handle:\n        value = handle.read()\n",
])
def test_opaque_try_and_with_preserved_whole_without_global_fallback(region):
    source = "def f(x):\n    if x is None:\n        return 0\n" + region + "    log(value)\n    return value\n"
    view = context(source, 5)
    assert view.fallback_reason is None
    opaque_end = 3 + len(region.splitlines())
    assert set(range(4, opaque_end + 1)) <= set(view.retained_lines)
    assert 3 not in view.retained_lines
    assert opaque_end + 1 not in view.retained_lines
    check_maps(source, view)


def test_branch_destination_does_not_flood_opposite_arm():
    source = "def f(x):\n    if x:\n        left()\n    else:\n        right()\n    return 1\n"
    view = context(source, 2, end=6)
    assert {1, 2, 6} <= set(view.retained_lines)
    assert 3 not in view.retained_lines and 5 not in view.retained_lines
    assert view.metadata["resolved_targets"][0]["destination_statement"] == 6
    check_maps(source, view)


def test_exit_branch_and_multiline_predicate_coordinates():
    source = "def f(x):\n    if (x and\n            x > 1):\n        return x\n"
    view = context(source, 3, end=0)
    assert {2, 3} <= set(view.retained_lines)
    assert view.metadata["resolved_targets"][0]["destination_kind"] == "exit"
    assert 0 not in view.retained_lines
    check_maps(source, view)


def test_output_snippet_explicitly_omits_intermediate_definitions_and_effects():
    source = "def f(x):\n    x += 1\n    y = x * 2\n    irrelevant = 123\n    return y\n"
    view = context(source, 2)
    assert set(view.retained_lines) == {1, 2, 5}
    assert "Output evidence only" in view.text
    assert view.metadata["output_evidence_lines"] == [5]
    check_maps(source, view)


def test_support_closure_excludes_unused_large_constant_and_import():
    source = ("from math import sqrt\nimport statistics\nBASE = 2\nLIMIT = BASE + 1\n"
              "UNUSED = " + repr("x" * 3000) + "\ndef f(x):\n    return sqrt(x) + LIMIT\n")
    view = context(source, 7)
    support = view.metadata["support_context"]
    assert "BASE = 2" in support and "LIMIT = BASE + 1" in support and "import sqrt" in support
    assert "UNUSED" not in support and "statistics" not in support
    assert "statistics" not in view.metadata["retained_reference_names"]
    check_maps(source, view)


def test_class_constructor_and_relevant_state_have_exact_original_map():
    source = ("from decimal import Decimal\nUNUSED = 5\nclass C:\n    factor = 2\n"
              "    other = 8\n    def __init__(self, x):\n        self.x = Decimal(x)\n"
              "    def f(self):\n        return self.x * self.factor\n")
    view = context(source, 9, name="C.f@8")
    assert set(view.metadata["support_retained_lines"]) == {1, 3, 4, 6, 7}
    check_maps(source, view)


def test_duplicate_class_ancestor_uses_selected_node_identity():
    source = "class C:\n    wrong = 1\n    def f(self): return 1\nclass C:\n    right = 2\n    def f(self): return self.right\n"
    view = context(source, 6, name="C.f@6")
    assert "right = 2" in view.metadata["support_context"]
    assert "wrong" not in view.metadata["support_context"]
    check_maps(source, view)


@pytest.mark.parametrize("source,name,line,reason", [
    ("A = 1\ndef f(): return A\n", None, 1, "module/class"),
    ("def f():\n    x = 1; return x\n", "f", 2, "multiple statements"),
])
def test_explicit_reference_fallbacks(source, name, line, reason):
    view = context(source, line, name=name)
    assert reason in view.fallback_reason
    check_maps(source, view)


def test_wrong_file_falls_back_without_claiming_resolution():
    view = build_adaptive_context("def f():\n    return 1\n", "f", {Target("other.py", 2)}, path="fixture.py")
    assert view.fallback_reason == "unresolved coverage targets"
    assert view.metadata["unresolved_targets"][0]["reason"] == "wrong_file"


def test_async_await_does_not_force_whole_callable_fallback():
    source = "async def f(x):\n    if x is None:\n        return 0\n    result = await x\n    log(result)\n    return result\n"
    view = context(source, 4)
    assert view.fallback_reason is None
    assert set(view.retained_lines) == {1, 2, 4, 6}
    check_maps(source, view)
    ast.parse(source)


def test_loop_break_continue_else_has_original_edges():
    source = ("def f(xs):\n    for x in xs:\n        if x < 0:\n            continue\n"
              "        if x == 0:\n            break\n    else:\n        return 1\n    return 0\n")
    view = context(source, 6)
    edges = view.metadata["cfg_edges"]
    assert (4, 2) in edges and (6, 9) in edges and (2, 8) in edges
    assert (6, 8) not in edges
    assert {2, 5, 6, 9} <= set(view.retained_lines)
    check_maps(source, view)


def test_decorator_and_nested_function_are_retained_locally():
    source = ("from decorators import wrap\n@wrap\ndef f(x):\n    def helper(y):\n"
              "        return y + 1\n    if x is None:\n        return 0\n    result = helper(x)\n"
              "    audit(result)\n    return result\n")
    view = context(source, 8)
    assert view.fallback_reason is None
    assert {2, 3, 4, 5, 6, 8, 10} <= set(view.retained_lines)
    assert 7 not in view.retained_lines and 9 not in view.retained_lines
    assert "from decorators import wrap" in view.metadata["support_context"]
    check_maps(source, view)


def test_actual_local_token_reduction_includes_markers_and_support():
    import tiktoken

    noise = "\n".join(f"        audit_{index}('unrelated sibling diagnostic {index}')" for index in range(30))
    source = f"def f(x):\n    if x < 0:\n{noise}\n        return -1\n    answer = x + 1\n    return answer\n"
    target_line = len(source.splitlines()) - 1
    view = context(source, target_line)
    original = build_context(source, "f", {Target("fixture.py", target_line)}, "full", path="fixture.py")
    encoding = tiktoken.get_encoding("o200k_base")
    new_tokens = len(encoding.encode(view.text + view.metadata["support_context"]))
    full_tokens = len(encoding.encode(original.text + original.metadata["support_context"]))
    assert new_tokens < full_tokens / 2
    assert view.source_hash == original.source_hash
    check_maps(source, view)


def test_header_target_does_not_force_full_callable():
    source = "def f(x):\n    print(x)\n    return x\n"
    view = context(source, 1)
    assert view.fallback_reason is None
    assert view.retained_lines == [1]
    assert view.metadata["header_target_lines"] == [1]
    check_maps(source, view)


def test_full_retention_has_no_marker_overhead():
    source = "def f(x):\n    y = x + 1\n    return y\n"
    view = build_adaptive_context(source, "f", {Target("fixture.py", n) for n in (1, 2, 3)}, path="fixture.py")
    assert view.text == source
    assert view.metadata["line_map"] == [1, 2, 3]


def test_join_output_does_not_reintroduce_covered_sibling_definitions():
    source = ("def f(x):\n    if x:\n        out = 1\n    else:\n        out = 2\n"
              "    result = str(out)\n    return result\n")
    view = context(source, 3)
    assert set(view.retained_lines) == {1, 2, 3, 7}
    assert view.metadata["output_added_statement_lines"] == [7]
    assert "Output evidence only" in view.text
    check_maps(source, view)


@pytest.mark.parametrize("head", ["if x:", "for x in xs:", "while x:"])
def test_original_else_separator_preserves_visible_guard(head):
    source = f"def f(x, xs):\n    {head}\n        return 1\n    else:\n        y = 2\n    return y\n"
    view = context(source, 5)
    assert 4 in view.retained_lines
    assert "    else:" in view.text
    assert view.text.index("    else:") < view.text.index("        y = 2")
    check_maps(source, view)


@pytest.mark.parametrize("head", ["if x:", "for x in xs:", "while x:"])
@pytest.mark.parametrize("separator", ["    else :\n", "    else\t:\n", "    else \\\n        :\n"])
def test_tokenized_else_keeps_spaced_and_continued_original_separator(head, separator):
    source = f"def f(x, xs):\n    {head}\n        return 1\n{separator}        y = 2\n    return y\n"
    ast.parse(source)
    criterion = next(n for n, line in enumerate(source.splitlines(), 1) if "y = 2" in line)
    view = context(source, criterion)
    separator_lines = set(range(4, criterion))
    assert separator_lines <= set(view.retained_lines)
    assert separator.rstrip("\n") in view.text
    assert view.text.index(separator.splitlines()[0]) < view.text.index("        y = 2")
    assert criterion in view.retained_lines
    check_maps(source, view)


def test_nested_elif_spaced_else_and_comments_have_correct_ownership():
    source = ("def f(x):\n    if x == 0:\n        return 0\n    elif (x ==\n          1):\n"
              "        # else : is only a comment\n        return 1\n    else : # actual separator\n"
              "        value = 2\n    return value\n")
    view = context(source, 9)
    assert {4, 5, 8, 9} <= set(view.retained_lines)
    assert 7 not in view.retained_lines
    assert "    else : # actual separator" in view.text
    check_maps(source, view)
