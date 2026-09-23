"""Coverage-directed original excerpts; a prompt heuristic, never executable slicing."""
from __future__ import annotations

import ast
import copy
import io
import tokenize
from hashlib import sha256
from typing import Any

import networkx as nx
import tiktoken

from adaptive_testgen.analysis.source import select_target
from adaptive_testgen.context.evidence import criterion_edge_graph, criterion_evidence
from adaptive_testgen.context.legacy import _Pruner
from adaptive_testgen.schema import ContextView, Target

_CONTROLS = (ast.If, ast.For, ast.While)


def _span(node: ast.AST) -> set[int]:
    start = min([getattr(node, "lineno", 1),
                 *[d.lineno for d in getattr(node, "decorator_list", [])]])
    return set(range(start, (getattr(node, "end_lineno", start) or start) + 1))


def _header(node: ast.AST) -> set[int]:
    body = getattr(node, "body", [])
    if not body:
        return _span(node)
    start = min(_span(node))
    # A same-line body is inseparable from its header.
    return set(range(start, max(start + 1, body[0].lineno)))


def _render(lines: list[str], selected: set[int], path: str | None) -> tuple[str, list[int | None]]:
    """Detached, explicitly located fragments; no synthetic executable statements."""
    output: list[str] = []
    mapping: list[int | None] = []
    numbers = sorted(selected)
    index = 0
    while index < len(numbers):
        first = last = numbers[index]
        index += 1
        while index < len(numbers) and numbers[index] == last + 1:
            last = numbers[index]
            index += 1
        output.append(f"# L{first}-{last}")
        mapping.append(None)
        output.extend(lines[first - 1:last])
        mapping.extend(range(first, last + 1))
    return "\n".join(output) + ("\n" if output else ""), mapping


def _build_adaptive_proposal(source: str, qualname: str | None, missing: set[Target],
                             *, path: str | None = None, force_full: bool = False,
                             criterion_closure: bool = False) -> ContextView:
    """Keep coverage predecessors and output evidence, with local opaque regions.

    Unsupported control flow stays atomic. Output expressions are explicitly incomplete evidence,
    not a sound Python alias/effect slice. Execute only original SUT.
    """
    tree = ast.parse(source)
    target = select_target(tree, qualname)
    lines = source.splitlines()
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    else_spans = [(keyword.start[0], colon.end[0], keyword.start[1])
                  for keyword, colon in zip(tokens, tokens[1:], strict=False)
                  if keyword.type == tokenize.NAME and keyword.string == "else"
                  and colon.type == tokenize.OP and colon.string == ":"]
    original = _span(target) if not isinstance(target, ast.Module) else set(range(1, len(lines) + 1))
    nodes: dict[int, ast.stmt] = {}
    parents: dict[int, set[int]] = {}
    graph = nx.DiGraph()
    opaque: list[dict[str, Any]] = []
    duplicate = False

    def register(body: list[ast.stmt], ancestors: set[int]) -> None:
        nonlocal duplicate
        for node in body:
            if node.lineno in nodes:
                duplicate = True
            nodes[node.lineno] = node
            parents[node.lineno] = ancestors.copy()
            graph.add_node(node.lineno)
            if isinstance(node, _CONTROLS):
                register(node.body, ancestors | {node.lineno})
                register(node.orelse, ancestors | {node.lineno})
            elif any(isinstance(n, (ast.Try, ast.TryStar, ast.With, ast.AsyncWith,
                                    ast.AsyncFor, ast.Match, ast.Await, ast.Yield,
                                    ast.YieldFrom, ast.Lambda, ast.ListComp, ast.SetComp,
                                    ast.DictComp, ast.GeneratorExp, ast.FunctionDef,
                                    ast.AsyncFunctionDef, ast.ClassDef)) for n in ast.walk(node)):
                opaque.append({"kind": type(node).__name__, "start": node.lineno,
                               "end": node.end_lineno, "policy": "whole_region"})

    def block(body: list[ast.stmt], following: int | None,
              break_to: int | None = None, continue_to: int | None = None) -> int | None:
        current = following
        for node in reversed(body):
            line = node.lineno
            if isinstance(node, ast.If):
                successors = [block(node.body, current, break_to, continue_to),
                              block(node.orelse, current, break_to, continue_to)]
            elif isinstance(node, (ast.For, ast.While)):
                successors = [block(node.body, line, current, line),
                              block(node.orelse, current, break_to, continue_to)]
            elif isinstance(node, (ast.Return, ast.Raise)):
                successors = []
            elif isinstance(node, ast.Break):
                successors = [break_to]
            elif isinstance(node, ast.Continue):
                successors = [continue_to]
            else:
                successors = [current]
            graph.add_edges_from((line, nxt) for nxt in successors if nxt is not None)
            current = line
        return current

    body = getattr(target, "body", [])
    register(body, set())
    block(body, None)
    resolved: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    seeds: set[int] = set()
    destinations: set[int] = set()
    header_targets: list[int] = []

    def owner(number: int) -> int | None:
        candidates = [n for n in nodes.values() if number in _span(n)]
        return min(candidates, key=lambda n: (len(_span(n)), -n.lineno)).lineno if candidates else None

    for item in sorted(missing, key=lambda t: (t.path, t.line, t.end or -1)):
        found = owner(item.line)
        if path is not None and item.path != path:
            unresolved.append({**item.to_dict(), "reason": "wrong_file"})
            continue
        if (item.end is not None and item.end > 0 and owner(item.end) is None
                and item.end not in _header(target)):
            unresolved.append({**item.to_dict(), "reason": "no_destination_source_region"})
        if found is None:
            if item.line in _header(target):
                header_targets.append(item.line)
                resolved.append({**item.to_dict(), "region": "target_header"})
            else:
                unresolved.append({**item.to_dict(), "reason": "no_source_region"})
            continue
        seeds.add(found)
        destination = owner(item.end) if item.end is not None and item.end > 0 else None
        if destination is not None:
            destinations.add(destination)
        resolved.append({**item.to_dict(), "statement": found,
                         "destination_statement": destination,
                         "destination_kind": "exit" if item.end is not None and item.end <= 0
                         else "region" if destination is not None
                         else "external_or_header" if item.end is not None else None,
                         "precision": "statement_or_atomic_region"})
    reason = None
    if isinstance(target, (ast.Module, ast.ClassDef)):
        reason = "module/class reference view"
    elif duplicate:
        reason = "multiple statements on one line"
    elif unresolved:
        reason = "unresolved coverage targets"
    elif not missing:
        reason = "no remaining targets; full reference view"
    if force_full:
        reason = reason or "no source token saving"
    edge_evidence: dict[str, Any] = {}
    if criterion_closure and not reason:
        graph, edge_evidence = criterion_edge_graph(graph, nodes, parents, resolved)
    kept = set(seeds) | destinations
    predecessor_lines: set[int] = set()
    allowed: set[int] = set()
    definition_lines: set[int] = set()
    effect_lines: set[int] = set()
    unresolved_output_locals: list[dict[str, Any]] = []
    if not reason:
        for seed in seeds:
            if criterion_closure:
                kept.update(criterion_evidence(graph, seed, nodes, parents,
                                               lambda node: _header(node) if isinstance(node, _CONTROLS) else _span(node)))
            else:
                kept.update(nx.ancestors(graph, seed))
        predecessor_lines = kept.copy()
        # Output snippets expose assertions without retaining every intervening call.
        outputs = {line for seed in seeds for line in nx.descendants(graph, seed)
                   if isinstance(nodes[line], (ast.Return, ast.Raise))}
        kept.update(outputs)
        # Bound output closure to the criterion region. Ancestors of a return
        # alone would pull in already covered sibling assignments at every join.
        allowed = set(seeds)
        for seed in seeds:
            allowed.update(nx.ancestors(graph, seed))
            allowed.update(nx.descendants(graph, seed))

        loads: dict[int, set[str]] = {}
        writes: dict[int, set[str]] = {}
        effect_names: dict[int, set[str]] = {}
        aliases: dict[str, set[str]] = {}
        for line, node in nodes.items():
            region = _header(node) if isinstance(node, _CONTROLS) else _span(node)
            children = [child for child in ast.walk(node) if getattr(child, "lineno", line) in region]
            loads[line] = {child.id for child in children if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load)}
            writes[line] = {child.id for child in children if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Store)}
            if isinstance(node, ast.AugAssign):
                loads[line].update(writes[line])
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                writes[line].add(node.name)
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                writes[line].update(alias.asname or alias.name.split(".")[0] for alias in node.names)
            effect_names[line] = set()
            for child in children:
                if isinstance(child, ast.Call) or isinstance(child, (ast.Attribute, ast.Subscript)) and isinstance(child.ctx, (ast.Store, ast.Del)):
                    effect_names[line].update(ref.id for ref in ast.walk(child) if isinstance(ref, ast.Name))
            # Only direct local aliases are inferred; arbitrary Python aliasing
            # remains outside the explicit heuristic contract.
            if line in allowed and isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Name):
                for name in writes[line]:
                    aliases.setdefault(name, set()).add(node.value.id)
                    aliases.setdefault(node.value.id, set()).add(name)
        locals_ = set().union(*writes.values()) if writes else set()
        arguments = getattr(target, "args", None)
        parameters = {arg.arg for arg in ast.walk(arguments) if isinstance(arg, ast.arg)} if arguments else set()
        pending = [(line, name) for line in outputs for name in loads[line]]
        visited: set[tuple[int, str]] = set()
        while pending:
            consumer, name = pending.pop()
            if (consumer, name) in visited:
                continue
            visited.add((consumer, name))
            related_names = {name}
            frontier = [name]
            while frontier:
                current = frontier.pop()
                for alias in aliases.get(current, set()) - related_names:
                    related_names.add(alias)
                    frontier.append(alias)
            candidates = {line for line in allowed if line != consumer and nx.has_path(graph, line, consumer)}
            definitions = {line for line in candidates if writes[line] & related_names}
            effects = {line for line in candidates if effect_names[line] & related_names}
            if name in locals_ and name not in parameters and not any(name in writes[line] for line in definitions):
                unresolved_output_locals.append({"consumer_line": consumer, "name": name,
                                                  "reason": "no_definition_in_criterion_region_reaches_consumer"})
            definition_lines.update(definitions)
            effect_lines.update(effects)
            for line in definitions | effects:
                kept.add(line)
                pending.extend((line, read) for read in loads[line])
                for parent_line in parents[line]:
                    kept.add(parent_line)
                    pending.extend((parent_line, read) for read in loads[parent_line])
        for line in list(kept):
            kept.update(parents[line])
        retained = _header(target)
        for line in kept:
            node = nodes[line]
            retained.update(_header(node) if isinstance(node, _CONTROLS) else _span(node))
    else:
        retained = original.copy()
    def separators(selected: set[int]) -> None:
        for statement in nodes.values():
            if not isinstance(statement, _CONTROLS) or not statement.orelse:
                continue
            if any(selected & _span(child) for child in statement.orelse):
                # else has no AST node. Preserve its original separator whenever
                # its suite is shown, including loop-else; elif owns its own header.
                first = (statement.body[-1].end_lineno or statement.body[-1].lineno) + 1
                last = statement.orelse[0].lineno
                for keyword_line, colon_line, column in else_spans:
                    if first <= keyword_line <= last and column == statement.col_offset:
                        selected.update(range(keyword_line, colon_line + 1))

    separators(retained)
    # Get references from original regions, never parse incomplete rendered snippets.
    references: set[str] = set()
    for reference in ast.walk(target):
        if isinstance(reference, ast.Name) and isinstance(reference.ctx, ast.Load) and reference.lineno in retained:
            references.add(reference.id)
    support: set[int] = set()

    def add(node: ast.AST, *, header: bool = False) -> None:
        selected = _header(node) if header else _span(node)
        support.update(selected - retained)
        for ref in ast.walk(node):
            if (isinstance(ref, ast.Name) and isinstance(ref.ctx, ast.Load)
                    and ref.lineno in selected):
                references.add(ref.id)

    def ancestors(body: list[ast.stmt]) -> list[ast.stmt] | None:
        for node in body:
            if node is target:
                return []
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                chain = ancestors(node.body)
                if chain is not None:
                    return [node, *chain]
        return None

    for parent in ancestors(tree.body) or []:
        add(parent, header=True)
        if isinstance(parent, ast.ClassDef):
            for member in parent.body:
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)) and member.name in {"__init__", "__new__"} and member is not target:
                    add(member)
            # Class state has attribute references, not only lexical Name loads.
            attrs = {n.attr for n in ast.walk(target)
                     if isinstance(n, ast.Attribute) and n.lineno in retained}
            for member in parent.body:
                if isinstance(member, (ast.Assign, ast.AnnAssign)) and any(
                    isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id in attrs
                    for n in ast.walk(member)
                ):
                    add(member)
    bindings: list[tuple[ast.stmt, set[str]]] = []
    for node in tree.body:
        names: set[str] = set()
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = {a.asname or (a.name.split('.')[0] if isinstance(node, ast.Import) else a.name)
                     for a in node.names}
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        # Callable dependency bodies belong to dependency lookup, not support duplication.
        if names:
            bindings.append((node, names))
    while True:
        before = (set(references), set(support))
        for node, names in bindings:
            if references & names or '*' in names:
                add(node)
        if before == (references, support):
            break
    output_lines: set[int] = set()
    if not reason:
        primary_lines = _header(target)
        for line in predecessor_lines:
            node = nodes[line]
            primary_lines.update(_header(node) if isinstance(node, _CONTROLS) else _span(node))
        separators(primary_lines)
        output_lines = retained - primary_lines
    if retained == original:
        text = "\n".join(lines[n - 1] for n in sorted(original)) + "\n"
        mapping: list[int | None] = list(sorted(original))
    else:
        # One source-ordered view: output evidence is already part of retained.
        # Its provenance remains in metadata, without duplicate rendering labels.
        text, mapping = _render(lines, retained, path)
    support_text, support_map = _render(lines, support, path)
    metadata: dict[str, Any] = {"algorithm_version": "adaptive_criterion_predicates_v8",
                        "renderer_version": "source_ordered_ranges_v4", "qualname": qualname,
                        "path": path, "line_map": mapping, "support_context": support_text,
                        "support_line_map": support_map, "support_retained_lines": sorted(support),
                        "resolved_targets": resolved, "unresolved_targets": unresolved,
                        "opaque_regions": [{**r, "retained": r["start"] in retained} for r in opaque],
                        "retained_reference_names": sorted(references),
                        "header_target_lines": sorted(header_targets),
                        "output_evidence_lines": sorted(output_lines),
                        "output_evidence_policy": "criterion-region bounded local definitions/effects for reachable exits; no alias/effect completeness claim",
                        "output_allowed_statement_lines": sorted(allowed),
                        "output_definition_statement_lines": sorted(definition_lines),
                        "output_effect_statement_lines": sorted(effect_lines),
                        "output_alias_policy": "direct local Name aliases only; arbitrary Python aliasing remains unresolved",
                        "unresolved_output_locals": sorted(unresolved_output_locals, key=lambda item: (item["consumer_line"], item["name"])),
                        "predecessor_statement_lines": sorted(predecessor_lines),
                        "output_added_statement_lines": sorted(kept - predecessor_lines) if not reason else [],
                        "retained_statement_lines": sorted({n.lineno for n in ast.walk(target)
                            if isinstance(n, ast.stmt) and n.lineno in retained}),
                        "original_statement_lines": sorted({n.lineno for n in ast.walk(target)
                            if isinstance(n, ast.stmt)}),
                        "cfg_edges": sorted(graph.edges), "edge_evidence": edge_evidence, "prompt_only": True,
                        "semantics": "criterion/control/reaching lexical definition and output evidence heuristic; local opaque regions; no semantic equivalence guarantee"}
    return ContextView(text, "adaptive", sorted(retained), sha256(source.encode()).hexdigest(), reason, metadata)


class _CriterionPruner(_Pruner):
    """Retain demanded predicates even when their selected suites disappear."""

    def __init__(self, kept: set[int], predicates: set[int]):
        super().__init__(kept)
        self.predicates = predicates

    def block(self, body: list[ast.stmt]) -> list[ast.stmt]:
        result: list[ast.stmt] = []
        for statement in body:
            selected = super().block([statement])
            if (not selected and isinstance(statement, ast.If)
                    and statement.lineno in self.kept
                    and statement.lineno in self.predicates):
                # A placeholder records absence of evidence, not the behavior
                # of the original branch. It never receives original-head credit.
                node = copy.deepcopy(statement)
                placeholder = ast.copy_location(ast.Pass(), node)
                placeholder._legacy_synthetic = True  # type: ignore[attr-defined]
                placeholder._adaptive_omitted_branch = True  # type: ignore[attr-defined]
                node.body, node.orelse = [placeholder], []
                selected = [node]
                self.rewrites.append({'kind': 'empty_target_if_evidence',
                                      'original_lines': [node.lineno]})
            result.extend(selected)
        return result


def _structured_proposal(source: str, qualname: str | None, proposal: ContextView) -> ContextView:
    """Render the selected original statement regions with explicit rewrite origins."""
    original_target = select_target(ast.parse(source), qualname)
    original_nodes = {n.lineno: n for n in ast.walk(original_target) if isinstance(n, ast.stmt)}
    target = copy.deepcopy(original_target)
    if not isinstance(target, (ast.FunctionDef, ast.AsyncFunctionDef)) or proposal.fallback_reason:
        return proposal
    demanded = {line for item in proposal.metadata['resolved_targets']
                for line in (item.get('statement'), item.get('destination_statement'))
                if isinstance(line, int) and isinstance(original_nodes.get(line), ast.If)}
    pruner = _CriterionPruner(set(proposal.metadata['retained_statement_lines']), demanded)
    target.body = pruner.block(target.body)
    if not target.body:
        proposal.fallback_reason = 'structured reconstruction removed every body statement'
        return proposal
    ast.fix_missing_locations(target)
    text = ast.unparse(target) + '\n'
    reconstructed = ast.parse(text).body[0]
    before = [n for n in ast.walk(target) if isinstance(n, ast.stmt)]
    after = [n for n in ast.walk(reconstructed) if isinstance(n, ast.stmt)]
    origins = [{'rendered_line': new.lineno,
                'original_line': None if getattr(old, '_legacy_synthetic', False) else old.lineno,
                'kind': type(old).__name__} for old, new in zip(before, after, strict=True)]
    omitted_lines = {new.lineno for old, new in zip(before, after, strict=True)
                     if getattr(old, '_adaptive_omitted_branch', False)}
    rendered_lines = text.splitlines()
    for line in omitted_lines:
        rendered_lines[line - 1] += '  # omitted branch; original behavior unspecified'
    text = '\n'.join(rendered_lines) + '\n'
    retained: set[int] = set()
    actual = [n for n in before if not getattr(n, '_legacy_synthetic', False)]
    for node in actual:
        original = original_nodes[node.lineno]
        retained.update(_header(original) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, *_CONTROLS))
                        else _span(original))
    predicates = {line for rewrite in pruner.rewrites for line in rewrite['original_lines']}
    proposal.text = text
    proposal.retained_lines = sorted(retained)
    proposal.metadata.update(renderer='ast.unparse; original expression regions with guard rewrite provenance',
                             renderer_version='structured_criterion_predicates_v8',
                             omitted_branch_placeholder_lines=sorted(omitted_lines),
                             statement_origins=origins, rewrites=pruner.rewrites,
                             retained_predicate_lines=sorted(predicates),
                             retained_statement_lines=sorted({n.lineno for n in actual}),
                             line_map=[None] * len(text.splitlines()))
    return proposal


def build_adaptive_context(source: str, qualname: str | None, missing: set[Target],
                           *, path: str | None = None) -> ContextView:
    """Select only genuinely deleted, smaller, criterion-preserving prompt excerpts."""
    proposal = _build_adaptive_proposal(source, qualname, missing, path=path, criterion_closure=True)
    full = _build_adaptive_proposal(source, qualname, missing, path=path, force_full=True, criterion_closure=True)
    tree = select_target(ast.parse(source), qualname)
    body = getattr(tree, 'body', [])
    executable = {n.lineno for n in ast.walk(tree) if isinstance(n, ast.stmt) and n is not tree
                  and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)
                           and isinstance(n.value.value, str))}
    uncovered = {t.line for t in missing if path is None or t.path == path}
    all_regions_missing = bool(executable) and executable <= uncovered
    if not all_regions_missing:
        proposal = _structured_proposal(source, qualname, proposal)
    semantic = set(proposal.retained_lines) | set(proposal.metadata.get('retained_predicate_lines', []))
    resolved = proposal.metadata['resolved_targets']
    criterion_ok = not proposal.metadata['unresolved_targets'] and all(
        item['line'] in semantic or item.get('statement') in semantic for item in resolved)
    # Explicitly preserve positive branch destination evidence as well as source criteria.
    criterion_ok = criterion_ok and all(
        item.end is None or item.end <= 0 or item.end in semantic
        or any(record.get('path') == item.path and record.get('line') == item.line
               and record.get('end') == item.end
               and record.get('destination_statement') in semantic for record in resolved)
        for item in missing)
    original_heads = set(proposal.metadata['original_statement_lines'])
    retained_heads = set(proposal.metadata['retained_statement_lines'])
    deleted = len(original_heads - retained_heads)
    encoding = tiktoken.get_encoding('o200k_base')
    proposed_tokens = len(encoding.encode(proposal.text, disallowed_special=()))
    full_tokens = len(encoding.encode(full.text, disallowed_special=()))
    docstring_preserved = not body or not isinstance(body[0], ast.Expr) or not isinstance(body[0].value, ast.Constant) or not isinstance(body[0].value.value, str) or body[0].lineno in retained_heads
    use_proposal = (not proposal.fallback_reason and not all_regions_missing and criterion_ok
                    and docstring_preserved and deleted > 0 and proposed_tokens < full_tokens)
    chosen = proposal if use_proposal else full
    reason = ('all original statement regions missing' if all_regions_missing else
              'target criterion lost in reconstruction' if not criterion_ok else
              'original docstring lost' if not docstring_preserved else
              'no original statement deletion' if not deleted else 'no source token saving')
    chosen.fallback_reason = proposal.fallback_reason or (None if use_proposal else reason)
    chosen.metadata.update(source_token_encoding='o200k_base', proposed_source_tokens=proposed_tokens,
                           full_source_tokens=full_tokens, selected_source_tokens=proposed_tokens if use_proposal else full_tokens,
                           source_selection_policy='positive original statement deletion and strict token saving and retained criteria',
                           source_selection_reason='genuine deletion with token saving' if use_proposal else chosen.fallback_reason,
                           proposal_used=use_proposal, proposed_deleted_statement_heads=deleted,
                           criterion_retention_verified=criterion_ok,
                           retained_target_seed_lines=sorted({item.get('statement', item['line']) for item in resolved} & semantic))
    if not use_proposal:
        chosen.metadata['unused_reduction_proposal'] = {
            'evidence_status': 'constructed_but_not_selected', 'source_tokens': proposed_tokens,
            'deleted_statement_heads': deleted,
            **{key: proposal.metadata.get(key) for key in (
                'output_evidence_lines', 'output_allowed_statement_lines', 'output_definition_statement_lines',
                'output_effect_statement_lines', 'unresolved_output_locals', 'predecessor_statement_lines',
                'output_added_statement_lines', 'retained_statement_lines', 'statement_origins', 'rewrites', 'edge_evidence')},
        }
    return chosen
