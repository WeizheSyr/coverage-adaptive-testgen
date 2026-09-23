"""Statement CFG and flow-insensitive dependence analysis with explicit scope."""

from __future__ import annotations

import ast
from dataclasses import dataclass

import networkx as nx


@dataclass
class SourceModel:
    tree: ast.Module
    target: ast.AST
    qualname: str | None
    statements: dict[int, ast.stmt]
    parents: dict[int, set[int]]
    graph: nx.DiGraph
    fallback: str | None


def select_target(tree: ast.Module, qualname: str | None) -> ast.AST:
    if qualname is None:
        return tree
    # Source-level duplicates (property accessors, overload-style definitions)
    # require an explicit original definition line rather than silently taking last.
    requested_line: int | None = None
    if "@" in qualname:
        qualname, line_text = qualname.rsplit("@", 1)
        requested_line = int(line_text)
    matches: dict[str, list[ast.AST]] = {}

    def visit(body: list[ast.stmt], prefix: str = "") -> None:
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = prefix + node.name
                matches.setdefault(name, []).append(node)
                visit(node.body, name + ".")

    visit(tree.body)
    if qualname not in matches:
        raise ValueError(f"Target not found: {qualname}")
    choices = matches[qualname]
    if requested_line is not None:
        choices = [
            node
            for node in choices
            if getattr(node, "lineno", None) == requested_line
            or any(d.lineno == requested_line for d in getattr(node, "decorator_list", []))
        ]
    if len(choices) != 1:
        raise ValueError(f"Ambiguous or missing target: {qualname}; specify qualname@original_line")
    return choices[0]


def analyze(source: str, qualname: str | None) -> SourceModel:
    tree = ast.parse(source)
    target = select_target(tree, qualname)
    statements: dict[int, ast.stmt] = {}
    parents: dict[int, set[int]] = {}
    graph = nx.DiGraph()
    reasons: set[str] = set()
    unsupported = (
        ast.Try,
        ast.TryStar,
        ast.With,
        ast.AsyncWith,
        ast.AsyncFor,
        ast.Match,
        ast.Yield,
        ast.YieldFrom,
        ast.Await,
        ast.Lambda,
        ast.ListComp,
        ast.SetComp,
        ast.DictComp,
        ast.GeneratorExp,
    )
    for node in ast.walk(target):
        if isinstance(node, unsupported):
            reasons.add(type(node).__name__)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node is not target:
                reasons.add("nested definition")
            if node.decorator_list:
                reasons.add("decorators")
        if isinstance(node, ast.AsyncFunctionDef):
            reasons.add("async function")
    if isinstance(target, (ast.Module, ast.ClassDef)):
        reasons.add("module/class scope")

    def register(body: list[ast.stmt], ancestors: set[int]) -> None:
        for node in body:
            if node.lineno in statements:
                reasons.add("multiple statements on one line")
            statements[node.lineno] = node
            parents[node.lineno] = ancestors.copy()
            graph.add_node(node.lineno)
            if isinstance(node, (ast.If, ast.For, ast.While)):
                register(node.body, ancestors | {node.lineno})
                register(node.orelse, ancestors | {node.lineno})

    body = getattr(target, "body", [])
    register(body, set())

    def block(
        items: list[ast.stmt],
        following: int | None,
        break_to: int | None = None,
        continue_to: int | None = None,
    ) -> int | None:
        current = following
        for node in reversed(items):
            line = node.lineno
            successors: list[int | None]
            if isinstance(node, ast.If):
                successors = [
                    block(node.body, current, break_to, continue_to),
                    block(node.orelse, current, break_to, continue_to),
                ]
            elif isinstance(node, (ast.While, ast.For)):
                exhausted = block(node.orelse, current, break_to, continue_to)
                successors = [block(node.body, line, current, line), exhausted]
            elif isinstance(node, (ast.Return, ast.Raise)):
                successors = []
            elif isinstance(node, ast.Break):
                successors = [break_to]
            elif isinstance(node, ast.Continue):
                successors = [continue_to]
            else:
                successors = [current]
            for successor in successors:
                if successor is not None:
                    graph.add_edge(line, successor)
            current = line
        return current

    block(body, None)
    return SourceModel(
        tree, target, qualname, statements, parents, graph, ", ".join(sorted(reasons)) or None
    )


def own_nodes(node: ast.stmt) -> list[ast.AST]:
    """Header expressions for compound statements; entire simple statements."""
    if isinstance(node, (ast.If, ast.While)):
        return list(ast.walk(node.test))
    if isinstance(node, ast.For):
        return [*ast.walk(node.target), *ast.walk(node.iter)]
    return list(ast.walk(node))


def dependency_slice(model: SourceModel, seeds: set[int]) -> set[int]:
    """Backward may-dependence closure, all reaching definitions conservatively included.

    Control ancestors and effectful statements are roots. Heap aliasing is approximated
    by keeping every attribute/subscript access and every call. No path feasibility.
    """
    definitions: dict[str, set[int]] = {}
    reads: dict[int, set[str]] = {}
    kept = set(seeds)
    for line, statement in model.statements.items():
        nodes = own_nodes(statement)
        reads[line] = {
            n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
        }
        for node in nodes:
            if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                definitions.setdefault(node.id, set()).add(line)
            if isinstance(
                node,
                (
                    ast.Call,
                    ast.Attribute,
                    ast.Subscript,
                    ast.Global,
                    ast.Nonlocal,
                    ast.Raise,
                    ast.Return,
                    ast.Break,
                    ast.Continue,
                ),
            ):
                kept.add(line)
        if isinstance(statement, ast.AugAssign) and isinstance(statement.target, ast.Name):
            reads[line].add(statement.target.id)
    while True:
        expanded = set(kept)
        for line in kept:
            expanded.update(model.parents[line])
            for name in reads[line]:
                expanded.update(definitions.get(name, set()))
        if expanded == kept:
            return kept
        kept = expanded
