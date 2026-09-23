"""Conservative original branch-site exposure accounting for prompt-only views."""
from __future__ import annotations

import ast
import io
import tokenize
from hashlib import sha256
from typing import Any

from adaptive_testgen.analysis.source import select_target
from adaptive_testgen.schema import ContextView, Target


def measure_branch_size(source: str, qualname: str | None, view: ContextView,
                        universe: set[Target], requested: set[Target], *, path: str,
                        anchors: dict[str, str] | None = None) -> dict[str, Any]:
    """Count all canonical alternatives at exposed sites, never endpoint-filter them.

    AST origin metadata is producer provenance, not a semantic equivalence proof.
    Unsupported mappings retain decisions conservatively without inventing evidence.
    """
    if sha256(source.encode()).hexdigest() != view.source_hash:
        raise ValueError('Context source hash mismatch')
    lines = source.splitlines()
    target = select_target(ast.parse(source), qualname)
    start, end = getattr(target, 'lineno', 1), getattr(target, 'end_lineno', len(lines))
    decorators = getattr(target, 'decorator_list', [])
    if decorators:
        start = min(start, *(node.lineno for node in decorators))
    branches = {t for t in universe if t.path == path and t.end is not None
                and start <= t.line <= end}
    sites = {t.line for t in branches}
    nodes = [n for n in ast.walk(target) if isinstance(n, ast.stmt)]
    controls = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With,
                ast.AsyncWith, ast.Try, ast.Match)
    ambiguities: list[dict[str, Any]] = []

    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))

    def character_column(line: int, byte_column: int) -> int:
        return len(lines[line - 1].encode('utf-8')[:byte_column].decode('utf-8'))

    def region(node: ast.stmt) -> set[int]:
        stop = node.end_lineno or node.lineno
        headers = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, *controls, ast.TryStar)
        if isinstance(node, headers):
            # The first depth-zero colon ends a compound statement header.
            # Exclude trailing comment/blank lines before its first body statement.
            expression = getattr(node, 'test', getattr(node, 'iter', getattr(node, 'subject', None)))
            expression_end = ((expression.end_lineno, character_column(expression.end_lineno, expression.end_col_offset))
                              if expression is not None else (node.lineno, character_column(node.lineno, node.col_offset)))
            node_start = (node.lineno, character_column(node.lineno, node.col_offset))
            node_end = (node.end_lineno or node.lineno,
                        character_column(node.end_lineno or node.lineno, node.end_col_offset or node.col_offset))
            depth = 0
            stop = node.lineno
            for token in tokens:
                if token.start > node_end:
                    break
                if token.start < node_start:
                    continue
                if token.type == tokenize.OP:
                    if token.string in {'(', '[', '{'}:
                        depth += 1
                    elif token.string in {')', ']', '}'}:
                        depth -= 1
                    elif token.string == ':' and depth == 0 and token.start >= expression_end:
                        stop = token.end[0]
                        break
            return {line for line in range(node.lineno, stop + 1)
                    if lines[line - 1].strip() and not lines[line - 1].lstrip().startswith('#')}
        return set(range(node.lineno, stop + 1))

    owners: dict[int, ast.stmt] = {}
    for line in sites:
        found = [n for n in nodes if line in region(n)]
        if found:
            smallest = min(len(region(n)) for n in found)
            found = [n for n in found if len(region(n)) == smallest]
        if len(found) == 1:
            owners[line] = found[0]
        else:
            ambiguities.append({'line': line, 'reason': 'unmapped_or_ambiguous_original_site'})
    exposed: set[int] = set()
    mapping_ok = True
    if str(view.metadata.get('renderer', '')).startswith('ast.unparse'):
        origins = view.metadata.get('statement_origins')
        if not isinstance(origins, list):
            mapping_ok = False
        else:
            for origin in origins:
                line = origin.get('original_line')
                if line is None:
                    continue
                matches = [n for n in nodes if n.lineno == line and type(n).__name__ == origin.get('kind')]
                if len(matches) != 1:
                    mapping_ok = False
                    continue
                exposed.update(region(matches[0]))
            for rewrite in view.metadata.get('rewrites', []):
                if rewrite.get('kind') in {'invert_guard', 'merge_elif_guard'}:
                    for line in rewrite.get('original_lines', []):
                        matches = [n for n in nodes if n.lineno == line and isinstance(n, ast.If)]
                        if len(matches) != 1:
                            mapping_ok = False
                        else:
                            exposed.update(region(matches[0]))
            # Producer lists can preserve predicates merged into another statement.
            for line in view.metadata.get('retained_predicate_lines', []):
                matches = [n for n in nodes if n.lineno == line and isinstance(n, controls)]
                if len(matches) == 1:
                    exposed.update(region(matches[0]))
                else:
                    mapping_ok = False
    else:
        line_map = view.metadata.get('line_map')
        if not isinstance(line_map, list) or len(line_map) != len(view.text.splitlines()):
            mapping_ok = False
        else:
            for rendered, original in zip(view.text.splitlines(), line_map, strict=True):
                if original is None:
                    continue
                if type(original) is not int or not 1 <= original <= len(lines) or rendered != lines[original - 1]:
                    raise ValueError('Invalid original line map')
                exposed.add(original)
    anchor_lines: set[int] = set()
    for coordinate, text in (anchors or {}).items():
        try:
            line = int(coordinate)
        except ValueError as exc:
            raise ValueError('Invalid anchor coordinate') from exc
        if str(line) != coordinate or not 1 <= line <= len(lines) or text != lines[line - 1]:
            raise ValueError('Anchor differs from original physical source')
        anchor_lines.add(line)
    uncertain = sites - owners.keys()
    if not mapping_ok:
        uncertain = set(sites)
        ambiguities.append({'reason': 'incomplete_or_unsupported_view_provenance'})

    def evidence(line: int, shown: set[int]) -> bool:
        return line in shown

    def counts(shown: set[int], original: bool = False) -> dict[str, Any]:
        kept = sites if original else {line for line in sites
                                     if line in uncertain or bool(region(owners[line]) & shown)}
        alternatives = sorted((t for t in branches if t.line in kept), key=lambda t: (t.line, t.end or 0))
        result: dict[str, Any] = {'decisions': len(kept), 'alternatives': len(alternatives),
            'decision_sites': [{'path': path, 'line': line} for line in sorted(kept)],
            'branch_targets': [t.to_dict() for t in alternatives]}
        if not original:
            result.update(decision_reduction_rate=1-len(kept)/len(sites) if sites else None,
                          alternative_reduction_rate=1-len(alternatives)/len(branches) if branches else None)
        return result

    union = exposed | anchor_lines
    retention = []
    for item in sorted((t for t in requested if t.path == path and t.end is not None),
                       key=lambda t: (t.line, t.end or 0)):
        if item.line in owners and region(owners[item.line]) & union and not region(owners[item.line]) <= union:
            ambiguities.append({'line': item.line, 'reason': 'partial_original_criterion_region'})
        source_ok = (item in branches and item.line not in uncertain
                     and region(owners[item.line]) <= union)
        destination = evidence(item.end, union) if item.end is not None and item.end > 0 else None
        # A symbolic exit has no physical destination. Do not abs() or infer an oracle.
        status = 'retained' if source_ok and destination is not False else 'not_retained'
        retention.append({'target': item.to_dict(), 'source_evidence': source_ok,
                          'positive_destination_evidence': destination,
                          'symbolic_exit_identity_preserved': source_ok if destination is None else None,
                          'symbolic_exit_evidence': 'unknown' if item.end is not None and item.end <= 0 else None,
                          'status': status})
    retained = sum(r['status'] == 'retained' for r in retention)
    return {'schema_version': 'original-branch-exposure-v1',
            'original': counts(set(), True), 'source_only': counts(exposed),
            'source_and_anchors': counts(union),
            'requested_retention': {'branches': retention, 'retained_count': retained,
                                   'total': len(retention), 'rate': retained/len(retention) if retention else None},
            'ambiguities': ambiguities}
