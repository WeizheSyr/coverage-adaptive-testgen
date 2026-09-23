"""Bounded lexical evidence closure for prompt excerpts, not executable slicing."""
from __future__ import annotations

import ast
from collections.abc import Callable
from typing import Any

import networkx as nx


def _key(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _key(node.value)
        return f'{base}.{node.attr}' if base else None
    return None


def criterion_evidence(graph: Any, seed: int, nodes: dict[int, ast.stmt],
                       parents: dict[int, set[int]], region: Callable[[ast.AST], set[int]]) -> set[int]:
    """Retain criterion inputs, predecessor guards and direct may-effects.

    Names and dotted attributes are lexical evidence identities, not a heap model.
    Aliases are direct Name assignments; dynamic dispatch/aliasing and exception
    feasibility are unresolved. Unsupported compound regions stay indivisible.
    """
    loads: dict[int, set[str]] = {}
    writes: dict[int, set[str]] = {}
    effects: dict[int, set[str]] = {}
    aliases: dict[str, set[str]] = {}
    for line, node in nodes.items():
        children = [n for n in ast.walk(node) if getattr(n, 'lineno', line) in region(node)]
        owners = {id(child): parent for parent in children for child in ast.iter_child_nodes(parent)}

        def refs(items: list[ast.AST], owners: dict[int, ast.AST] = owners) -> set[str]:
            found = set()
            for child in items:
                if isinstance(child, (ast.Name, ast.Attribute)) and isinstance(child.ctx, ast.Load):
                    owner = owners.get(id(child))
                    if isinstance(owner, ast.Attribute) and owner.value is child:
                        continue
                    name = _key(child)
                    if name:
                        found.add(name)
            return found

        loads[line] = refs(children)
        writes[line] = {name for child in children if isinstance(child, (ast.Name, ast.Attribute))
                        and isinstance(child.ctx, (ast.Store, ast.Del)) if (name := _key(child))}
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            writes[line].add(node.name)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            writes[line].update(a.asname or a.name.split('.')[0] for a in node.names)
        effects[line] = set()
        for child in children:
            if isinstance(child, ast.Call):
                if isinstance(child.func, ast.Attribute) and (name := _key(child.func.value)):
                    effects[line].add(name)
                arguments = [*child.args, *[keyword.value for keyword in child.keywords]]
                effects[line].update(refs([n for argument in arguments for n in ast.walk(argument)]))
            if isinstance(child, ast.Subscript) and isinstance(child.ctx, (ast.Store, ast.Del)):
                if name := _key(child.value):
                    effects[line].add(name)
        if isinstance(node, ast.AugAssign):
            loads[line].update(writes[line])
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Name):
            for name in writes[line]:
                if '.' not in name:
                    aliases.setdefault(name, set()).add(node.value.id)
                    aliases.setdefault(node.value.id, set()).add(name)

    def expanded(names: set[str]) -> set[str]:
        result = set(names)
        for name in names:
            base, _, suffix = name.partition('.')
            pending, visited = [base], {base}
            while pending:
                current = pending.pop()
                for alias in aliases.get(current, set()) - visited:
                    visited.add(alias)
                    pending.append(alias)
            result.update(alias + ('.' + suffix if suffix else '') for alias in visited)
        return result

    def relevant(definitions: set[str], consumed: set[str]) -> bool:
        return any(a == b or a.startswith(b + '.') or b.startswith(a + '.')
                   for a in expanded(definitions) for b in expanded(consumed))

    predecessors = nx.ancestors(graph, seed)
    kept = {seed} | {line for line in predecessors if isinstance(nodes[line], (ast.If, ast.For, ast.While,
                                                                            ast.Break, ast.Continue))}
    # An earlier guard may reject the path to a criterion. Keep its terminating
    # branch evidence instead of AST-pruning it into an unconditional suffix.
    guards = {line for line in kept if isinstance(nodes[line], (ast.If, ast.For, ast.While))}
    kept.update(line for line, node in nodes.items()
                if isinstance(node, (ast.Return, ast.Raise)) and parents[line] & guards)
    if nodes:
        first = nodes[min(nodes)]
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
            kept.add(first.lineno)
    pending = list(kept)
    visited: set[int] = set()
    while pending:
        consumer = pending.pop()
        if consumer in visited:
            continue
        visited.add(consumer)
        definitions = {line for line in nx.ancestors(graph, consumer)
                       if relevant(writes[line] | effects[line], loads[consumer])}
        for line in (definitions | parents[consumer]) - kept:
            kept.add(line)
            pending.append(line)
    return kept
