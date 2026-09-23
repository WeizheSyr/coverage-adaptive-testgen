#!/usr/bin/env python
"""Compare prompt-only code deletion at identical historical sent coverage states."""
from __future__ import annotations

import argparse
import ast
import csv
import inspect
import json
from hashlib import sha256
from pathlib import Path
from typing import Any

import tiktoken

from adaptive_testgen.analysis.source import analyze
from adaptive_testgen.context import build_context
from adaptive_testgen.evaluation.context_audit import reconstruct
from adaptive_testgen.schema import ContextView, Coverage, Target

STRATEGIES = ("full", "cfg", "legacy_backward", "adaptive")


def decode_target_payload(text: str) -> list[dict[str, Any]]:
    """Historical list and compact-v2 dict; works with frozen old core imports."""
    value = json.loads(text)
    if isinstance(value, list):
        return value
    return ([{"path": value["path"], "line": line, "end": None} for line in value["lines"]]
            + [{"path": value["path"], "line": line, "end": end} for line, end in value["branches"]])


def statement_counts(source: str, qualname: str | None, view: ContextView) -> dict[str, Any]:
    """Report original-coordinate evidence, never compare unparsed AST counts blindly."""
    target = analyze(source, qualname).target
    nodes = [node for node in ast.walk(target) if isinstance(node, ast.stmt)]
    # For original-line renderers a statement head survives iff its original line survives.
    # This counts statement starts, not a claim that every surviving compound body is intact.
    retained = set(view.retained_lines)
    evidence = "original_line_retention"
    if view.metadata.get("renderer", "").startswith("ast.unparse"):
        origins = view.metadata.get("statement_origins")
        if not isinstance(origins, list):
            raise ValueError("Rewritten view lacks statement origin evidence")
        retained = {item["original_line"] for item in origins if item.get("original_line") is not None}
        evidence = "rewritten_ast_statement_origins_excluding_synthetic"
    heads = sum(node.lineno in retained for node in nodes)
    original_lines = {node.lineno for node in nodes}
    duplicate_heads = len(nodes) - len(original_lines)
    return {"original_ast_statements": len(nodes), "retained_original_statement_heads": heads,
            "deleted_original_statement_heads": len(nodes) - heads,
            "statement_head_retention_ratio": heads / len(nodes) if nodes else None,
            "same_line_statement_ambiguity": duplicate_heads,
            "count_definition": "all original ast.stmt including target wrapper; surviving original statement heads; descendants counted separately; synthetic passes excluded",
            "retention_evidence": evidence,
            "renderer_statement_metadata": {k: v for k, v in view.metadata.items() if 'statement' in k or 'mapping' in k or 'rewrite' in k}}


def target_retention(missing: set[Target], view: ContextView) -> dict[str, Any]:
    retained = set(view.retained_lines)
    lines = {target.line for target in missing}
    destinations = {target.end for target in missing if target.end is not None and target.end > 0}
    semantic = retained | set(view.metadata.get("retained_predicate_lines", [])) | set(view.metadata.get("retained_target_seed_lines", []))
    resolved = view.metadata.get("resolved_targets", [])
    criteria = []
    for target in sorted(missing, key=lambda item: (item.path, item.line, item.end or -1)):
        matched = [item for item in resolved if item.get("path") == target.path and item.get("line") == target.line and item.get("end") == target.end]
        origin = matched[0].get("statement") if len(matched) == 1 else None
        criteria.append({"target": target.to_dict(), "mapped_statement": origin,
                         "original_coordinate_represented": target.line in retained,
                         "verbatim_line_mapped": target.line in view.metadata.get("line_map", []),
                         "criterion_retained": target.line in semantic or origin in semantic,
                         "rewritten_predicate_retained": target.line in set(view.metadata.get("retained_predicate_lines", []))})
    return {"criterion_records": criteria, "retained_criteria": sum(item["criterion_retained"] for item in criteria),
            "criterion_count": len(criteria),"target_source_lines": len(lines), "retained_target_source_lines": len(lines & retained),
            "missing_target_source_lines": sorted(lines - retained),
            "positive_branch_destination_lines": len(destinations),
            "retained_positive_branch_destination_lines": len(destinations & retained),
            "negative_exit_destinations": sum(target.end is not None and target.end <= 0 for target in missing),
            "line_map_entries": len(view.metadata.get('line_map', [])),
            "line_map_source_coordinates": sorted({line for line in view.metadata.get('line_map', []) if isinstance(line, int) and line > 0})}


def compare_state(source: str, qualname: str | None, missing: set[Target], path: str,
                  historical: dict[str, Any], strategies: tuple[str, ...] = STRATEGIES) -> list[dict[str, Any]]:
    encoding = tiktoken.get_encoding('o200k_base')
    tokens = lambda text: len(encoding.encode(text, disallowed_special=()))  # noqa: E731
    source_lines = source.splitlines()
    full = build_context(source, qualname, missing, 'full', path=path)
    full_tokens = tokens(full.text)
    shared_support, shared_dependency = historical['support'], historical['dependency']
    original_content = historical['content']
    if original_content is None:
        raise ValueError('Historical prompt cannot be reconstructed')
    delimiter = f"Module/class support:\n{shared_support}\nSource view:\n"
    prefix, delimiter_found, remainder = original_content.partition(delimiter)
    if not delimiter_found or remainder != historical['source'] + '\nDependency summary:\n' + shared_dependency:
        raise ValueError('Historical prompt component boundary mismatch')
    results = []
    full_common = prefix + delimiter + full.text + '\nDependency summary:\n' + shared_dependency
    for strategy in strategies:
        view = build_context(source, qualname, missing, strategy, path=path)
        common = prefix + delimiter + view.text + '\nDependency summary:\n' + shared_dependency
        native_support = str(view.metadata.get('support_context', ''))
        native = prefix + 'Module/class support:\n' + native_support + '\nSource view:\n' + view.text + '\nDependency summary:\n' + shared_dependency
        retained = set(view.retained_lines)
        results.append({'strategy': strategy, 'actual_view_strategy': view.strategy,
                        'fallback_reason': view.fallback_reason,
                        'source_sha256': sha256(source.encode()).hexdigest(), 'qualname': qualname,
                        'original_scope_lines': len(full.retained_lines), 'retained_source_lines': len(retained),
                        'retained_nonblank_original_lines': sum(bool(source_lines[line - 1].strip()) for line in retained if 0 < line <= len(source_lines)),
                        'rendered_source_lines': len(view.text.splitlines()), 'source_tokens': tokens(view.text),
                        'source_bytes': len(view.text.encode()),
                        'source_token_retention_ratio': tokens(view.text) / full_tokens if full_tokens else None,
                        'shared_support_tokens': tokens(shared_support), 'shared_dependency_tokens': tokens(shared_dependency),
                        'common_prompt_tokens': tokens(common), 'full_common_prompt_tokens': tokens(full_common),
                        'common_prompt_token_retention_ratio': tokens(common) / tokens(full_common) if tokens(full_common) else None,
                        'native_support_tokens': tokens(native_support), 'native_support_prompt_tokens': tokens(native),
                        'rendered_source_sha256': sha256(view.text.encode()).hexdigest(),
                        'exact_full_source_text': view.text == full.text,
                        'retained_lines': sorted(retained), 'line_map': view.metadata.get('line_map'),
                        'predecessor_statement_count': len(view.metadata.get('predecessor_statement_lines', [])),
                        'output_added_statement_count': len(view.metadata.get('output_added_statement_lines', [])),
                        'statement_counts': statement_counts(source, qualname, view),
                        'target_retention': target_retention(missing, view),
                        'metadata': view.metadata})
    return results


def implementation_hashes() -> dict[str, str]:
    # PYTHONPATH may select a frozen worktree: hash imported implementations,
    # never assume the main checkout's source files were evaluated.
    context_directory = Path(inspect.getfile(build_context)).resolve().parent
    files = [Path(__file__).resolve(), *sorted(context_directory.glob("*.py")),
             Path(inspect.getfile(analyze)).resolve()]
    return {str(path): sha256(path.read_bytes()).hexdigest() for path in files}


def build_comparison(audit_path: Path) -> dict[str, Any]:
    code_hashes = implementation_hashes()
    audit = json.loads(audit_path.read_text())
    runs = {row['run_id']: row for row in audit['runs']}
    requests = audit['requests']
    rows = []
    skipped = []
    states: dict[str, Any] = {}
    for context in audit['contexts']:
        if context['status'] != 'sent_exact':
            skipped.append({'run_id': context['run_id'], 'context_index': context['context_index'], 'reason': context['status']})
            continue
        run_id, index = context['run_id'], context['context_index']
        if run_id not in states:
            checkpoint = Path(runs[run_id]['checkpoint'])
            if sha256(checkpoint.read_bytes()).hexdigest() != runs[run_id]['checkpoint_sha256']:
                raise ValueError(f'Changed checkpoint: {checkpoint}')
            states[run_id] = json.loads(checkpoint.read_text())['state']
        state = states[run_id]
        config = state['config']
        source_path = Path(config['project_root']) / config['target_file']
        source = source_path.read_text()
        saved = state['contexts'][index]
        if sha256(source.encode()).hexdigest() != saved['view']['source_hash']:
            raise ValueError(f'Changed original source: {source_path}')
        historical = reconstruct(state)[index]
        content = historical['content']
        if content is None:
            raise ValueError('Sent context reconstruction unexpectedly unavailable')
        target_json = content.split('Remaining original targets: ', 1)[1].split('\nModule/class support:', 1)[0]
        missing = Coverage.from_dict({'universe': decode_target_payload(target_json), 'covered': []}).universe
        qualname = saved.get('active_target', {}).get('qualname', config.get('qualname'))
        # Full equality audit provides actual active-prompt and retained-history frequencies separately.
        active = sum(row['run_id'] == run_id and row['active_context_index'] == index for row in requests)
        occurrences = sum(sum(indices == [index] for indices in row['context_indices_in_history']) for row in requests if row['run_id'] == run_id)
        state_key = sha256(json.dumps({'source_hash': saved['view']['source_hash'], 'qualname': qualname,
                                      'missing': decode_target_payload(target_json)}, sort_keys=True).encode()).hexdigest()
        for result in compare_state(source, qualname, missing, config['target_file'], historical):
            rows.append({**result, 'run_id': run_id, 'context_index': index, 'context_creation_round': historical['generation_round'],
                         'phase': 'after_rotation' if saved.get('reason') == 'criterion_rotation' else 'initial' if index == 0 else 'after_gain', 'module': config['target_file'],
                         'original_strategy': config['strategy'], 'original_history': config['history'],
                         'source_path': str(source_path), 'state_key': state_key,
                         'active_request_count': active, 'all_prompt_occurrences': occurrences,
                         'shared_support_sha256': sha256(historical['support'].encode()).hexdigest(),
                         'shared_dependency_sha256': sha256(historical['dependency'].encode()).hexdigest()})
    summary = []
    for strategy in STRATEGIES:
        members = [row for row in rows if row['strategy'] == strategy]
        unique = {row['state_key']: row for row in members}
        for weight_name in ('context_occurrence', 'unique_source_state', 'active_request', 'all_prompt_occurrences'):
            selected = list(unique.values()) if weight_name == 'unique_source_state' else members
            weights = [1 if weight_name in {'context_occurrence', 'unique_source_state'} else row['active_request_count'] if weight_name == 'active_request' else row['all_prompt_occurrences'] for row in selected]
            total = sum(weights)
            summary.append({'strategy': strategy, 'weighting': weight_name, 'weight_total': total,
                            'fallback_count': sum(weight for row, weight in zip(selected, weights, strict=True) if row['fallback_reason']),
                            'weighted_original_statements': sum(row['statement_counts']['original_ast_statements'] * weight for row, weight in zip(selected, weights, strict=True)),
                            'weighted_deleted_statement_heads': sum(row['statement_counts']['deleted_original_statement_heads'] * weight for row, weight in zip(selected, weights, strict=True)),
                            'mean_source_token_retention_ratio': sum((row['source_token_retention_ratio'] or 0) * weight for row, weight in zip(selected, weights, strict=True)) / total if total else None,
                            'mean_common_prompt_token_retention_ratio': sum((row['common_prompt_token_retention_ratio'] or 0) * weight for row, weight in zip(selected, weights, strict=True)) / total if total and weight_name != 'unique_source_state' else None,
                            'exact_full_text_count': sum(weight for row, weight in zip(selected, weights, strict=True) if row['exact_full_source_text'])})
    if implementation_hashes() != code_hashes:
        raise ValueError('Context implementation changed during comparison; rerun once edits settle')
    return {'schema_version': 1, 'paid_calls': 0, 'implementation_sha256': code_hashes, 'audit_path': str(audit_path),
            'audit_sha256': sha256(audit_path.read_bytes()).hexdigest(), 'strategies': STRATEGIES,
            'note': 'Descriptive same-state reconstruction, not generation outcomes. No independence/significance assumption. Unique-source-state aggregation pertains to source deletion; common-prompt averages are omitted for deduplicated source-state summaries because historical support/dependencies may differ.',
            'source_state_count': len({row['state_key'] for row in rows}),
            'sent_context_count': len(rows) // len(STRATEGIES), 'rows': rows, 'summary': summary, 'skipped_contexts': skipped}


def write_comparison(report: dict[str, Any], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=False)
    (output / 'comparison.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    for name in ('rows', 'summary'):
        values = report[name]
        with (output / f'{name}.csv').open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=sorted({key for row in values for key in row}))
            writer.writeheader()
            for row in values:
                writer.writerow({key: json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else value for key, value in row.items()})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', type=Path, default=Path('artifacts/context-audit-v2-final/audit.json'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = build_comparison(args.audit)
    write_comparison(report, args.output)
    print(json.dumps({key: report[key] for key in ('source_state_count', 'sent_context_count', 'summary')}, indent=2))


if __name__ == '__main__':
    main()
