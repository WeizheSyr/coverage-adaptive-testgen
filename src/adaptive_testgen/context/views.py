"""Render selected original source lines; never rewrite the program under test."""
from __future__ import annotations

import ast
from hashlib import sha256

import networkx as nx

from adaptive_testgen.analysis.source import analyze, dependency_slice
from adaptive_testgen.schema import ContextView, Target


def build_context(source: str, qualname: str | None, missing: set[Target],
                  strategy: str = "cfg", *, path: str | None = None) -> ContextView:
    if strategy == "adaptive":
        from adaptive_testgen.context.adaptive import build_adaptive_context

        return build_adaptive_context(source, qualname, missing, path=path)
    if strategy == "legacy_backward":
        from adaptive_testgen.context.legacy import build_legacy_context

        return build_legacy_context(source, qualname, missing, path=path)
    if strategy not in {"full", "cfg", "dependency"}:
        raise ValueError(f"Unknown context strategy: {strategy}")
    model = analyze(source, qualname)
    target = model.target
    start = min([getattr(target, "lineno", 1),
                 *[d.lineno for d in getattr(target, "decorator_list", [])]])
    stop = getattr(target, "end_lineno", len(source.splitlines()))
    lines = source.splitlines()
    original = set(range(start, stop + 1))
    support_lines: set[int] = set()
    def add_support(node: ast.AST) -> None:
        first = min([getattr(node, "lineno", 1),
                     *[d.lineno for d in getattr(node, "decorator_list", [])]])
        support_lines.update(range(first, getattr(node, "end_lineno", first) + 1))
    for node in model.tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.Assign, ast.AnnAssign)):
            add_support(node)
    # Preserve construction and class-level configuration surrounding a method.
    scope: ast.AST = model.tree
    for part in (qualname or "").split(".")[:-1]:
        children = [n for n in getattr(scope, "body", [])
                    if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                    and n.name == part]
        if not children:
            break
        scope = children[0]
        if isinstance(scope, ast.ClassDef):
            first = min([scope.lineno, *[d.lineno for d in scope.decorator_list]])
            support_lines.update(range(first, scope.body[0].lineno))
            for member in scope.body:
                if isinstance(member, (ast.Assign, ast.AnnAssign)) or (
                    isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and member.name in {"__init__", "__new__"} and member is not target
                ):
                    add_support(member)
    support_lines.difference_update(original)
    support_map = sorted(support_lines)
    support_context = "\n".join(lines[n - 1] for n in support_map)
    seeds: set[int] = set()
    resolved: list[dict[str, object]] = []
    unresolved: list[dict[str, object]] = []
    for item in sorted(missing, key=lambda t: (t.path, t.line, t.end or -1)):
        candidates = [node for node in model.statements.values()
                      if node.lineno <= item.line <= (node.end_lineno or node.lineno)]
        if (path is not None and item.path != path) or not candidates:
            unresolved.append(item.to_dict())
            continue
        node = min(candidates, key=lambda n: (n.end_lineno or n.lineno) - n.lineno)
        seeds.add(node.lineno)
        resolved.append({**item.to_dict(), "statement": node.lineno,
                         "destination_kind": "exit" if item.end is not None and item.end <= 0
                         else "line" if item.end is not None else None})
        # Branch source is the decision criterion; include its destination if in scope.
        if item.end is not None and item.end > 0:
            for statement in model.statements.values():
                if statement.lineno == item.end:
                    seeds.add(statement.lineno)
    reason = model.fallback if strategy != "full" else None
    if unresolved and strategy != "full":
        reason = "; ".join(filter(None, [reason, "unresolved coverage targets"]))
    if not missing and strategy != "full":
        reason = "; ".join(filter(None, [reason, "no remaining targets; full reference view"]))
    if strategy == "full" or reason:
        retained = original
    else:
        kept = set(seeds)
        if strategy == "cfg":
            for seed in seeds:
                kept.update(nx.ancestors(model.graph, seed))
                kept.update(nx.descendants(model.graph, seed))
        else:
            kept = dependency_slice(model, seeds)
        for line in list(kept):
            kept.update(model.parents[line])
        retained = set(original)
        # Remove complete unselected statements, but preserve compound headers and
        # separators for selected descendants. Omitted text is explicitly marked.
        for line, statement in model.statements.items():
            if line not in kept:
                retained.difference_update(range(line, (statement.end_lineno or line) + 1))
        # Function signature (including multiline annotations) is outside body statements.
    rendered: list[str] = []
    line_map: list[int | None] = []
    omitted = False
    for number in range(start, stop + 1):
        if number in retained:
            rendered.append(lines[number - 1])
            line_map.append(number)
            omitted = False
        elif not omitted:
            rendered.append("# ... omitted from prompt view ...")
            line_map.append(None)
            omitted = True
    return ContextView("\n".join(rendered) + "\n", strategy, sorted(retained),
                       sha256(source.encode()).hexdigest(), reason,
                       {"qualname": qualname, "path": path, "line_map": line_map,
                        "support_context": support_context, "support_line_map": support_map,
                        "resolved_targets": resolved, "unresolved_targets": unresolved,
                        "cfg_edges": sorted(model.graph.edges), "prompt_only": True,
                        "semantics": "independent CFG ancestors/descendants union" if strategy == "cfg"
                        else "conservative backward may-dependence" if strategy == "dependency"
                        else "full original target"})
