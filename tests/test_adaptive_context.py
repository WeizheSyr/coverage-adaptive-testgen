"""Handwritten coverage criteria exercise reduction without model/test-outcome oracles."""
import ast
from hashlib import sha256

import pytest

from adaptive_testgen.context.adaptive import _build_adaptive_proposal, build_adaptive_context
from adaptive_testgen.context.views import build_context
from adaptive_testgen.schema import Target


def context(source, criterion, *, name="f", end=None):
    # Mechanism tests inspect the reduction proposal separately from the public
    # deterministic selection gate, tested below with actual chosen views.
    return _build_adaptive_proposal(source, name, {Target("fixture.py", criterion, end)}, path="fixture.py")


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
    assert "# L5-5" in view.text
    assert "omitted" not in view.text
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
    assert opaque_end + 1 in view.retained_lines  # Unknown call may affect the returned object.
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


def test_output_closure_restores_needed_definition_but_omits_irrelevant_assignment():
    source = "def f(x):\n    x += 1\n    y = x * 2\n    irrelevant = 123\n    return y\n"
    view = context(source, 2)
    assert set(view.retained_lines) == {1, 2, 3, 5}
    assert view.metadata["output_evidence_lines"]
    assert "Output evidence only" not in view.text
    assert view.metadata["output_evidence_lines"] == [3, 5]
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
    assert set(view.retained_lines) == {1, 2, 4, 5, 6}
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
    assert 7 not in view.retained_lines and 9 in view.retained_lines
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
    assert set(view.retained_lines) == {1, 2, 3, 6, 7}
    assert view.metadata["output_added_statement_lines"] == [6, 7]
    assert view.metadata["output_evidence_lines"]
    assert "Output evidence only" not in view.text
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



def test_output_closure_includes_mutation_calls_aliases_and_augmented_assignments():
    source = ("def f(x):\n    hold = []\n    if x < 0:\n        return []\n"
              "    marker = x + 1\n    alias = hold\n    alias.append(marker)\n"
              "    mutate(hold)\n    ignored('unrelated')\n    out = str(hold)\n    return out\n")
    view = context(source, 5)
    assert {2, 6, 7, 8, 10, 11} <= set(view.retained_lines)
    assert 4 not in view.retained_lines and 9 not in view.retained_lines
    assert {7, 8} <= set(view.metadata["output_effect_statement_lines"])
    check_maps(source, view)
    augmented = "def f(x):\n    value = 2\n    marker = x\n    value += marker\n    return value\n"
    assert set(context(augmented, 3).retained_lines) == {1, 2, 3, 4, 5}


def test_omitted_sibling_definition_is_explicitly_unresolved_not_restored():
    source = "def f(x):\n    if x:\n        marker = 1\n    else:\n        value = 2\n    return value\n"
    view = context(source, 3)
    assert 5 not in view.retained_lines
    assert {"consumer_line": 6, "name": "value", "reason": "no_definition_in_criterion_region_reaches_consumer"} in view.metadata["unresolved_output_locals"]
    check_maps(source, view)


def test_slug_and_snake_output_definition_chains_are_restored():
    slug = ("def f(value, separator):\n    if not value:\n        return False\n"
            "    rex = '^a' + escape(separator) + '*$'\n    return match(rex, value) is not None\n")
    view = context(slug, 2)
    assert 4 in view.retained_lines
    assert not view.metadata["unresolved_output_locals"]
    snake = ("def f(value, separator):\n    if value:\n        re_map = {'_': DEFAULT}\n"
             "        template = '[a-z]+{sign}'\n        r = re_map.get(separator, compile(template.format(sign=escape(separator))))\n"
             "        return r.match(value) is not None\n    return False\n")
    view = context(snake, 2)
    assert {3, 4, 5, 6} <= set(view.retained_lines)
    assert not view.metadata["unresolved_output_locals"]
    check_maps(snake, view)


@pytest.mark.parametrize("run_id,round_id,required", [
    ("9328122fb8583f67763ab5c7", 10, {550}),
    ("33d38032db22d24d42e47ac6", 7, {330, 334, 335}),
    ("1e74c6f492f17c11651ff9f8", 5, {291}),
])
def test_actual_dev_v2_failure_snapshots_restore_output_definitions(run_id, round_id, required):
    import json
    from pathlib import Path

    from adaptive_testgen.schema import Coverage

    root = Path(__file__).parents[1]
    evidence = root / "artifacts/reports/module-elimination-dev-v2-extra-request-diagnosis/candidates.json"
    if not evidence.exists():
        pytest.skip("Optional original paid-run artifact; synthetic output regressions always run")
    row = next(item for item in json.loads(evidence.read_text()) if item["run_id"] == run_id and item["round"] == round_id)
    state = json.loads((root / row["checkpoint_path"]).read_text())["state"]
    request = json.loads((root / row["request_path"]).read_text())["request"]
    content = next(message["content"] for message in reversed(request["input"]) if message.get("role") == "user" and "Remaining original targets: " in message.get("content", ""))
    targets = json.loads(content.split("Remaining original targets: ", 1)[1].split("\nModule/class support:", 1)[0])
    missing = Coverage.from_dict({"universe": targets, "covered": []}).universe
    source = (Path(state["config"]["project_root"]) / row["module"]).read_text()
    view = build_adaptive_context(source, row["context_qualname"], missing, path=row["module"])
    if run_id == "9328122fb8583f67763ab5c7":
        # Historical repair targeted only invalid-input guard→False. V7 makes
        # that edge explicit; regex is still mandatory for the valid edge and
        # for an unconstrained predicate-line request (the original oracle bug).
        assert Target(row["module"], 547, 548) in missing
        assert 548 in view.retained_lines and 550 not in view.retained_lines
        for target in [Target(row["module"], 547, 550), Target(row["module"], 547)]:
            valid = build_adaptive_context(source, row["context_qualname"], {target}, path=row["module"])
            assert required <= set(valid.retained_lines)
            assert 552 in valid.retained_lines
            check_public_maps(source, valid)
    elif run_id == "33d38032db22d24d42e47ac6":
        # V8 keeps the false-edge predicate even when its true suite is omitted.
        # The regex oracle remains mandatory for the true edge and line-only case.
        assert Target(row["module"], 329, 342) in missing
        assert {329, 342} <= set(view.retained_lines)
        assert not required & set(view.retained_lines)
        assert 'omitted branch; original behavior unspecified' in view.text
        for target in [Target(row["module"], 329, 330), Target(row["module"], 329)]:
            valid = build_adaptive_context(source, row["context_qualname"], {target}, path=row["module"])
            assert required <= set(valid.retained_lines)
            assert 340 in valid.retained_lines
            check_public_maps(source, valid)
    else:
        assert required <= set(view.retained_lines)
    check_public_maps(source, view)
    if "flutils" in row["module"]:
        assert len(view.metadata["retained_statement_lines"]) < 30  # Full function has 39.
        assert 255 not in view.retained_lines  # Covered sibling minor-prerelease result.



def check_public_maps(source, view):
    if not view.metadata.get("renderer", "").startswith("ast.unparse"):
        check_maps(source, view)
        return
    original = {node.lineno for node in ast.walk(ast.parse(source)) if isinstance(node, ast.stmt)}
    assert view.metadata["line_map"] == [None] * len(view.text.splitlines())
    assert all(item["original_line"] is None or item["original_line"] in original
               for item in view.metadata["statement_origins"])
    assert len(view.metadata["statement_origins"]) == sum(isinstance(node, ast.stmt)
                                                        for node in ast.walk(ast.parse(view.text)))


def test_public_no_expansion_gate_uses_full_source_and_truthful_selected_maps():
    source = "def f(x):\n    if x:\n        out = 1\n    else:\n        out = 2\n    result = str(out)\n    return result\n"
    view = build_adaptive_context(source, "f", {Target("fixture.py", 3)}, path="fixture.py")
    assert view.retained_lines == [1, 2, 3, 6, 7]
    assert view.fallback_reason is None and view.metadata["proposal_used"]
    assert view.metadata["selected_source_tokens"] < view.metadata["full_source_tokens"]
    assert view.metadata["proposed_deleted_statement_heads"] == 1
    assert {3, 6, 7} <= set(view.metadata["retained_statement_lines"])
    assert 5 not in view.metadata["retained_statement_lines"]
    assert build_adaptive_context(source, "f", {Target("fixture.py", 3)}, path="fixture.py") == view
    check_public_maps(source, view)


def test_public_gate_preserves_fallback_precedence_and_special_token_literals():
    source = 'LABEL = "<|endoftext|>"\ndef f(): return LABEL\n'
    view = build_adaptive_context(source, None, {Target("fixture.py", 1)}, path="fixture.py")
    assert view.text == source
    assert view.fallback_reason == "module/class reference view"
    assert view.metadata["source_selection_reason"] == "module/class reference view"
    assert set(view.retained_lines) == {1, 2}
    check_maps(source, view)


def test_v4_output_and_primary_are_one_ordered_nonduplicated_excerpt():
    source = "def f(x):\n    if x:\n        return 1\n    y = 2\n    audit()\n    return y\n"
    view = _build_adaptive_proposal(source, "f", {Target("fixture.py", 2), Target("fixture.py", 4)}, path="fixture.py")
    mapped = [line for line in view.metadata["line_map"] if line is not None]
    assert mapped == sorted(set(mapped)) == [1, 2, 3, 4, 6]
    assert view.metadata["output_evidence_lines"] == [3, 6]
    assert view.text.count("# L") == 2
    assert view.text.index("return 1") < view.text.index("y = 2") < view.text.index("return y")
    assert "omitted" not in view.text
    assert view.metadata["renderer_version"] == "source_ordered_ranges_v4"
    assert {2, 4} <= set(view.retained_lines)
    check_maps(source, view)


def test_v4_short_function_savings_pass_same_strict_token_gate():
    source = ("def f(x):\n    if x < 0:\n"
              "        log('separate unrelated event separate unrelated event separate unrelated event ')\n"
              "        return -1\n    return x + 1\n")
    view = build_adaptive_context(source, "f", {Target("fixture.py", 5)}, path="fixture.py")
    assert view.metadata["proposal_used"]
    assert view.retained_lines == [1, 2, 4, 5]
    assert view.metadata["selected_source_tokens"] < view.metadata["full_source_tokens"]
    assert len(view.metadata["retained_statement_lines"]) < len(view.metadata["original_statement_lines"])
    check_public_maps(source, view)
