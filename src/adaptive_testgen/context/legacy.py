"""Controlled predecessor-only legacy elimination, rendered solely as prompt text."""
from __future__ import annotations

import ast
import copy
from typing import Any

import networkx as nx

from adaptive_testgen.analysis.source import analyze
from adaptive_testgen.schema import ContextView, Target


class _Pruner:
    def __init__(self, kept: set[int]):
        self.kept = kept
        self.rewrites: list[dict[str, Any]] = []

    def block(self, body: list[ast.stmt]) -> list[ast.stmt]:
        result = []
        for statement in body:
            if statement.lineno not in self.kept:
                continue
            node = copy.deepcopy(statement)
            if isinstance(node, ast.If):
                node.body = self.block(node.body)
                node.orelse = self.block(node.orelse)
                while not node.body and len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
                    child = node.orelse[0]
                    child.test = ast.BoolOp(op=ast.And(), values=[self.invert(node.test), child.test])
                    self.rewrites.append({'kind': 'merge_elif_guard', 'original_lines': [node.lineno, child.lineno]})
                    node = child
                if not node.body and node.orelse:
                    node.test = self.invert(node.test)
                    node.body, node.orelse = node.orelse, []
                    self.rewrites.append({'kind': 'invert_guard', 'original_lines': [node.lineno]})
                if not node.body:
                    continue
            elif isinstance(node, (ast.For, ast.While)):
                node.body = self.block(node.body)
                node.orelse = self.block(node.orelse)
                if not node.body:
                    placeholder = ast.copy_location(ast.Pass(), node)
                    placeholder._legacy_synthetic = True  # type: ignore[attr-defined]
                    node.body = [placeholder]
                    self.rewrites.append({'kind': 'empty_loop_pass', 'original_lines': [node.lineno]})
            result.append(node)
        return result

    @staticmethod
    def invert(condition: ast.expr) -> ast.expr:
        if isinstance(condition, ast.UnaryOp) and isinstance(condition.op, ast.Not):
            return condition.operand
        return ast.UnaryOp(op=ast.Not(), operand=condition)


def build_legacy_context(source: str, qualname: str | None, missing: set[Target],
                         *, path: str | None = None) -> ContextView:
    """Backward CFG closure and v3 guard rewrites; never execute reconstructed text.

    The graph is the shared modern statement CFG, not historical PyCFG. Expressions
    are preserved atomically instead of v3's generic line-filtering of AST children.
    Full original target is returned on unsupported or unresolved input.
    """
    # Local import permits views.build_context to dispatch this optional strategy.
    from adaptive_testgen.context.views import build_context

    cfg_reference = build_context(source, qualname, missing, 'cfg', path=path)
    # Every failure path starts from actual full original text, not a potentially
    # reduced CFG view; only a successful reconstruction replaces it.
    reference = build_context(source, qualname, missing, 'full', path=path)
    reference.fallback_reason = cfg_reference.fallback_reason
    reference.strategy = 'legacy_backward'
    reference.metadata.update(semantics='legacy v3 predecessor-only CFG closure with AST guard rewrites',
                              graph_provider='shared statement CFG; not historical PyCFG',
                              legacy_commit='941028aaca0d5b68047550ad3a25d7cdb00136d0',
                              legacy_source='src/code_elimination3.py', prompt_only=True)
    model = analyze(source, qualname)
    all_statements = {node.lineno: node for node in ast.walk(model.target)
                      if isinstance(node, ast.stmt) and node is not model.target}
    reference.metadata.update(original_statement_lines=sorted(all_statements),
                              retained_statement_lines=sorted(all_statements), rewrites=[])
    # Expression internals and unsupported compound regions remain opaque, intact
    # statements in the shared graph. Their presence must not disable elimination
    # elsewhere in an otherwise supported function.
    opaque_reasons = {'Try', 'TryStar', 'With', 'Lambda', 'ListComp', 'SetComp',
                      'DictComp', 'GeneratorExp'}
    reasons = set(model.fallback.split(', ')) if model.fallback else set()
    if reference.metadata['unresolved_targets'] or not missing or reasons - opaque_reasons:
        return reference
    reference.fallback_reason = None
    reference.metadata['opaque_constructs'] = sorted(reasons)
    if not isinstance(model.target, ast.FunctionDef):
        reference.fallback_reason = 'legacy elimination requires a synchronous function target'
        return reference
    seeds: set[int] = set()
    for resolved in reference.metadata['resolved_targets']:
        seeds.add(resolved['statement'])
        end = resolved.get('end')
        if end is not None and end > 0:
            owners = [node for node in model.statements.values()
                      if node.lineno <= end <= (node.end_lineno or node.lineno)]
            if owners:
                owner = min(owners, key=lambda node: (node.end_lineno or node.lineno) - node.lineno)
                seeds.add(owner.lineno)
                resolved['destination_statement'] = owner.lineno
    reference.metadata['seed_lines'] = sorted(seeds)
    kept = set(seeds)
    for seed in seeds:
        kept.update(nx.ancestors(model.graph, seed))
    for line in list(kept):
        kept.update(model.parents[line])
    pruner = _Pruner(kept)
    target = copy.deepcopy(model.target)
    target.body = pruner.block(target.body)
    if not target.body:
        # Do not reward a degenerate historical ``def target(...): pass`` reduction.
        reference.fallback_reason = 'legacy reconstruction would remove every body statement'
        return reference
    ast.fix_missing_locations(target)
    rendered = ast.unparse(target) + '\n'
    reconstructed = ast.parse(rendered).body[0]
    before = [node for node in ast.walk(target) if isinstance(node, ast.stmt)]
    after = [node for node in ast.walk(reconstructed) if isinstance(node, ast.stmt)]
    origins = [{'rendered_line': right.lineno,
                'original_line': None if getattr(left, '_legacy_synthetic', False) else left.lineno,
                'kind': type(left).__name__} for left, right in zip(before, after, strict=True)]
    actual = {node.lineno for node in before if node is not target
              and not getattr(node, '_legacy_synthetic', False)}
    retained = {model.target.lineno}
    for line in actual:
        statement = all_statements[line]
        if isinstance(statement, (ast.If, ast.For, ast.While)):
            retained.add(line)
        else:
            retained.update(range(line, (statement.end_lineno or line) + 1))
    predicates = {node.lineno for node in before if isinstance(node, (ast.If, ast.For, ast.While))}
    for rewrite in pruner.rewrites:
        if rewrite['kind'] in {'merge_elif_guard', 'invert_guard'}:
            predicates.update(rewrite['original_lines'])
    if not seeds <= actual | predicates:
        reference.fallback_reason = 'legacy reconstruction would discard a target predicate'
        return reference
    reference.text = rendered
    reference.retained_lines = sorted(retained)
    reference.metadata.update(
        # Every output line was AST-rendered, so none claims verbatim original text.
        line_map=[None] * len(rendered.splitlines()), statement_origins=origins,
        rewrites=pruner.rewrites, seed_lines=sorted(seeds), backward_closure_lines=sorted(kept),
        retained_statement_lines=sorted(actual), retained_predicate_lines=sorted(predicates),
        retained_target_seed_lines=sorted(seeds & (actual | predicates)),
        renderer='ast.unparse; expression children preserved atomically',
        downstream_context='unselected suffix/returns may be omitted, matching legacy backward policy',
    )
    return reference
