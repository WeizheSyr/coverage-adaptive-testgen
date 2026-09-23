#!/usr/bin/env python3
"""Model-free R→F→E token accounting; never infer billed/counterfactual performance."""
from __future__ import annotations

import argparse
import ast
import copy
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from typing import Any

import tiktoken

from adaptive_testgen.analysis.source import select_target
from adaptive_testgen.context import build_context
from adaptive_testgen.evaluation.branch_size import measure_branch_size
from adaptive_testgen.evaluation.context_audit import reconstruct
from adaptive_testgen.generation.engine import code_provenance
from adaptive_testgen.schema import ContextView, Coverage


def digest(text: str) -> str:
    return sha256(text.encode()).hexdigest()


def tokens(text: str) -> int:
    return len(tiktoken.get_encoding('o200k_base').encode(text, disallowed_special=()))


def components(r: int, f: int, e: int, status: str) -> dict[str, Any]:
    """Positive means saving; signed algebra must never be clipped."""
    result: dict[str, Any] = {'R': r, 'F': f, 'E': e, 'total_reduction': r-e,
                              'counterfactual_R_minus_F': r-f}
    if status == 'full_unchanged':
        assert r == e
        result.update(applied_format_reduction=0, applied_structure_reduction=0,
                      formatter_applied=False, decomposition_supported=True)
    elif status == 'ast_reduced':
        result.update(applied_format_reduction=r-f, applied_structure_reduction=f-e,
                      formatter_applied=True, decomposition_supported=True)
    else:
        result.update(applied_format_reduction=None, applied_structure_reduction=None,
                      formatter_applied=None, decomposition_supported=False)
    if result['decomposition_supported']:
        assert result['total_reduction'] == result['applied_format_reduction'] + result['applied_structure_reduction']
    return result


def decompose(source: str, qualname: str | None, view: ContextView,
              anchors: dict[str, str] | None = None) -> dict[str, Any]:
    """F preserves the entire selected AST; E is the selected actual renderer output."""
    target = select_target(ast.parse(source), qualname)
    full = build_context(source, qualname, set(), 'full')
    r, f, e = full.text, ast.unparse(target)+'\n', view.text
    reconstructed = ast.parse(f)
    normalized = reconstructed if isinstance(target, ast.Module) else reconstructed.body[0]
    assert ast.dump(target, include_attributes=False) == ast.dump(normalized, include_attributes=False)
    status = 'full_unchanged' if e == r else (
        'ast_reduced' if view.metadata.get('renderer', '').startswith('ast.unparse') else 'unsupported_non_ast_reduced')
    g = e
    if status == 'ast_reduced':
        # AST rendering marker must actually describe the selected E bytes.
        parsed = ast.parse(e)
        g = ast.unparse(parsed)+'\n'
        stripped = e.splitlines()
        declared = view.metadata.get('omitted_branch_placeholder_lines', [])
        assert isinstance(declared, list) and len(declared) == len(set(declared)), 'Invalid omission declaration'
        for line in declared:
            assert type(line) is int and 1 <= line <= len(stripped), 'Invalid omission line'
            suffix = '  # omitted branch; original behavior unspecified'
            assert stripped[line-1].endswith(suffix)
            assert stripped[line-1][:-len(suffix)].strip() == 'pass'
            origins_at_line = [o for o in view.metadata.get('statement_origins', []) if o.get('rendered_line') == line]
            assert len(origins_at_line) == 1 and origins_at_line[0].get('kind') == 'Pass' and 'original_line' in origins_at_line[0] and origins_at_line[0]['original_line'] is None, 'Omission marker must have one explicitly synthetic Pass origin'
            stripped[line-1] = stripped[line-1][:-len(suffix)]
        assert g == '\n'.join(stripped)+'\n', 'Unaccounted non-AST renderer bytes'
    nodes = [n for n in ast.walk(target) if isinstance(n, ast.stmt)]
    heads = {n.lineno for n in nodes}
    origins = view.metadata.get('statement_origins')
    retained = (heads if e == r else {n['original_line'] for n in origins if n.get('original_line') is not None}
                if isinstance(origins, list) else set(view.metadata.get('retained_statement_lines', view.retained_lines)))
    anchor_heads: set[int] = set()
    physical_lines = source.splitlines()
    for number, text in (anchors or {}).items():
        line = int(number)
        if not 1 <= line <= len(physical_lines) or physical_lines[line - 1] != text:
            raise ValueError('Anchor differs from original physical source')
        owners = [n for n in nodes if n.lineno <= line <= (n.end_lineno or n.lineno)]
        if owners:
            smallest = min((n.end_lineno or n.lineno) - n.lineno for n in owners)
            anchor_heads.update(n.lineno for n in owners if (n.end_lineno or n.lineno) - n.lineno == smallest)
    exposed = heads & (retained | anchor_heads)
    return {'status': status, 'texts': {'R': r, 'F': f, 'G': g, 'E': e},
            'source_tokens': components(tokens(r), tokens(f), tokens(e), status),
            'source_rendering': {'G_unannotated_pruned_tokens': tokens(g),
                'applied_pruning_guard_rewrite_F_minus_G': tokens(f)-tokens(g) if status=='ast_reduced' else 0,
                'applied_annotation_G_minus_E': tokens(g)-tokens(e) if status=='ast_reduced' else 0,
                'scope': 'F-E includes annotation cost; F-G isolates fixed AST pruning/guard rewrite, G-E explicit omission markers; full fallback applied zero'},
            'original_statement_nodes': len(nodes), 'original_statement_heads': len(heads),
            'retained_original_statement_heads': len(heads & retained),
            'deleted_original_statement_heads': len(heads-retained),
            'anchor_exposed_statement_heads': sorted(anchor_heads),
            'source_plus_anchors_retained_heads': len(exposed),
            'source_plus_anchors_deleted_heads': len(heads-exposed),
            'anchor_accounting_scope': 'Original target statements; any anchored part counts as exposure; deduplicated with source. Support/dependencies are separate components.',
            'AST_F_equality_verified': True, 'renderer': view.metadata.get('renderer'),
            'fallback_reason': view.fallback_reason, 'rewrites': view.metadata.get('rewrites', []),
            'source_sha256': digest(source), 'R_sha256': digest(r), 'F_sha256': digest(f), 'E_sha256': digest(e)}


def substitute(payload: dict[str, Any], context: dict[str, Any], texts: dict[str, str],
               *, actual: bool = False) -> dict[str, Any]:
    """Exactly replace active source only, preserving all other payload fields."""
    original = context['content']
    if actual and texts['E'] != context['source']:
        raise ValueError('Actual E differs from reconstructed sent source')
    positions = [i for i, m in enumerate(payload['input']) if m.get('role') == 'user' and m.get('content') == original]
    if not positions:
        raise ValueError('No exact active user-prompt occurrence')
    delimiter = f"Module/class support:\n{context['support']}\nSource view:\n"
    prefix, marker, tail = original.partition(delimiter)
    if not marker or tail != context['source']+'\nDependency summary:\n'+context['dependency']:
        raise ValueError('Cannot prove exact source-component boundaries')
    position = positions[-1]  # sent-context audit defines active as last exact source prompt
    out = {}
    for label, text in texts.items():
        proposed = copy.deepcopy(payload)
        proposed['input'][position]['content'] = prefix+delimiter+text+'\nDependency summary:\n'+context['dependency']
        serialized = json.dumps(proposed, sort_keys=True)
        out[label] = {'tokens': tokens(serialized), 'serialized_sha256': digest(serialized)}
    actual_serialized = json.dumps(payload, sort_keys=True)
    if actual and out['E']['serialized_sha256'] != digest(actual_serialized):
        raise ValueError('Actual E substitution changed complete payload serialization')
    return {'active_message_position': position, 'measurements': out,
            'actual_serialized_sha256': digest(actual_serialized),
            'actual_E_payload_equality_verified': actual,
            'actual_serialized_tokens': tokens(json.dumps(payload, sort_keys=True))}


def targets(text: str) -> list[dict[str, Any]]:
    value = json.loads(text)
    return value if isinstance(value, list) else (
        [{'path': value['path'], 'line': n, 'end': None} for n in value['lines']]
        + [{'path': value['path'], 'line': n, 'end': e} for n, e in value['branches']])


def request_weights(requests: list[dict[str, Any]], run_id: str, index: int) -> dict[str, int]:
    related = [r for r in requests if r['run_id'] == run_id]
    exact = [r for r in related if r['match_status'] == 'exact_unique']
    ambiguous = [r for r in related if r['match_status'] != 'exact_unique']
    return {
        'active_request_count': sum(r['active_context_index'] == index for r in exact),
        'history_occurrence_count': sum(sum(v == [index] for v in r['context_indices_in_history']) for r in exact),
        'excluded_ambiguous_active_request_count': sum(r['active_context_index'] == index for r in ambiguous),
        'excluded_ambiguous_history_occurrence_count': sum(sum(v == [index] for v in r['context_indices_in_history']) for r in ambiguous),
    }


def build(audit_paths: list[Path], mode: str, strategies: list[str]) -> dict[str, Any]:
    provenance = code_provenance()
    contexts, requests, skipped = [], [], []
    hashes: dict[str, str] = {}

    def checked(path: Path, expected: str | None = None) -> Any:
        path = path.resolve()
        raw = path.read_bytes()
        h = sha256(raw).hexdigest()
        if expected is not None and h != expected:
            raise ValueError('Changed input: '+str(path))
        hashes[str(path)] = h
        return json.loads(raw)

    for audit_path in audit_paths:
        audit = checked(audit_path)
        states = {r['run_id']: checked(Path(r['checkpoint']), r['checkpoint_sha256'])['state'] for r in audit['runs']}
        history = {rid: reconstruct(s) for rid, s in states.items()}
        selected = {}
        for item in audit['contexts']:
            rid, index = item['run_id'], item['context_index']
            if item['status'] != 'sent_exact':
                skipped.append({'run_id': rid, 'context_index': index, 'reason': item['status']})
                continue
            state = states[rid]
            config = state['config']
            saved = state['contexts'][index]
            context = history[rid][index]
            source_path = Path(config['project_root'])/config['target_file']
            source = source_path.read_text()
            if digest(source) != saved['view']['source_hash']:
                raise ValueError('Changed original source')
            hashes[str(source_path.resolve())] = sha256(source_path.read_bytes()).hexdigest()
            qualname = saved.get('active_target', {}).get('qualname', config.get('qualname'))
            raw_targets = context['content'].split('Remaining original targets: ', 1)[1].split('\nModule/class support:', 1)[0]
            missing = Coverage.from_dict({'universe': targets(raw_targets), 'covered': []}).universe
            state_key = digest(json.dumps({'source': digest(source), 'qualname': qualname, 'missing': targets(raw_targets)}, sort_keys=True))
            views = [(config['strategy'], ContextView(**saved['view']))] if mode == 'actual' else [
                (s, build_context(source, qualname, missing, s, path=config['target_file'])) for s in strategies]
            for strategy, view in views:
                if mode == 'actual' and view.text != context['source']:
                    raise ValueError('Actual E differs from reconstructed sent source')
                row = decompose(source, qualname, view, saved.get('target_anchors'))
                row['branch_size'] = measure_branch_size(
                    source, qualname, view,
                    Coverage.from_dict(state['initial_coverage']).universe, missing,
                    path=config['target_file'], anchors=saved.get('target_anchors'))
                row.update(run_id=rid, context_index=index, strategy=strategy, original_strategy=config['strategy'],
                           module_id=config['project_root']+'::'+config['target_file'], module=config['target_file'],
                           qualname=qualname, state_key=state_key,
                           phase='after_rotation' if saved.get('reason') == 'criterion_rotation' else 'initial' if index == 0 else 'after_gain',
                           missing_target_count=len(missing), **request_weights(audit['requests'], rid, index),
                           generation_round=context['generation_round'], mode=mode)
                contexts.append(row)
                selected[rid, index, strategy] = row
        for request in audit['requests']:
            if request['match_status'] != 'exact_unique':
                skipped.append({'request_id': request['request_id'], 'reason': 'unknown_prompt_linkage'})
                continue
            rid, index = request['run_id'], request['active_context_index']
            saved_request = checked(Path(request['request_path']), request['request_sha256'])
            for strategy in ([states[rid]['config']['strategy']] if mode == 'actual' else strategies):
                row = selected.get((rid, index, strategy))
                if row is None:
                    skipped.append({'request_id': request['request_id'], 'strategy': strategy, 'reason': 'no_sent_context'})
                    continue
                payload = substitute(saved_request['request'], history[rid][index], row['texts'], actual=mode == 'actual')
                values = payload['measurements']
                requests.append({'request_id': request['request_id'], 'run_id': rid, 'context_index': index,
                                 'module_id': row['module_id'], 'module': row['module'], 'phase': row['phase'],
                                 'state_key': row['state_key'], 'strategy': strategy, 'original_strategy': row['original_strategy'],
                                 'mode': mode, 'status': row['status'], **payload,
                                 'payload_rendering': {'applied_pruning_guard_rewrite_F_minus_G': values['F']['tokens']-values['G']['tokens'] if row['status']=='ast_reduced' else 0,
                                     'applied_annotation_G_minus_E': values['G']['tokens']-values['E']['tokens'] if row['status']=='ast_reduced' else 0},
                                 'payload_tokens': components(*(values[k]['tokens'] for k in ('R', 'F', 'E')), row['status'])})
    summaries = []
    groups: dict[tuple, list] = defaultdict(list)
    for row in contexts:
        groups[row['module_id'], row['strategy'], row['original_strategy'], row['phase']].append(row)
    for (module, strategy, original_strategy, phase), members in groups.items():
        for weighting in ('context_instance', 'unique_state', 'active_request', 'history_occurrence'):
            chosen = list({r['state_key']: r for r in members}.values()) if weighting == 'unique_state' else members
            def weight(r, method=weighting):
                return r['active_request_count'] if method == 'active_request' else r['history_occurrence_count'] if method == 'history_occurrence' else 1
            supported = [r for r in chosen if r['source_tokens']['decomposition_supported']]
            sums = {key: sum(r['source_tokens'][key]*weight(r) for r in supported) for key in
                    ('R', 'F', 'E', 'total_reduction', 'applied_format_reduction', 'applied_structure_reduction')}
            branch_sums = {
                scope: {metric: sum(r['branch_size'][scope][metric]*weight(r) for r in chosen)
                        for metric in ('decisions', 'alternatives')}
                for scope in ('original', 'source_only', 'source_and_anchors')}
            for scope in ('source_only', 'source_and_anchors'):
                for metric in ('decisions', 'alternatives'):
                    before = branch_sums['original'][metric]
                    branch_sums[scope][metric+'_reduction_rate'] = (
                        1-branch_sums[scope][metric]/before if before else None)
            retained_targets = sum(r['branch_size']['requested_retention']['retained_count']*weight(r) for r in chosen)
            requested_targets = sum(r['branch_size']['requested_retention']['total']*weight(r) for r in chosen)
            summaries.append({'module_id': module, 'strategy': strategy, 'original_strategy': original_strategy,
                              'phase': phase, 'weighting': weighting,
                              'eligible_contexts': len(chosen), 'supported_contexts': len(supported),
                              'unsupported_contexts': len(chosen)-len(supported), 'supported_weight': sum(weight(r) for r in supported),
                              'branch_size': branch_sums,
                              'requested_branch_retention': {'retained': retained_targets, 'total': requested_targets,
                                                            'rate': retained_targets/requested_targets if requested_targets else None},
                              'branch_ambiguous_contexts': sum(bool(r['branch_size']['ambiguities']) for r in chosen), **sums})
    assert code_provenance() == provenance
    assert all(sha256(Path(p).read_bytes()).hexdigest() == h for p, h in hashes.items())
    return {'schema_version': 1, 'api_calls': 0, 'mode': mode, 'runtime': provenance,
            'implementation_script_sha256': sha256(Path(__file__).read_bytes()).hexdigest(), 'input_hashes': hashes,
            'tokenizer': 'o200k_base', 'payload_serialization': 'json.dumps(sort_keys=True), Python default ensure_ascii=True',
            'interpretation': 'Local accounting only. F-E combines pruning and guard rewriting under fixed AST rendering, not pure deletion or billed savings. Full unchanged views apply neither component; F is unused counterfactual. Negative terms retained. No causal/performance inference.',
            'contexts': contexts, 'requests': requests, 'module_summaries': summaries, 'skipped': skipped}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', type=Path, action='append', required=True)
    parser.add_argument('--mode', choices=['actual', 'counterfactual'], required=True)
    parser.add_argument('--strategies', nargs='+', default=['full', 'cfg', 'legacy_backward', 'adaptive'])
    parser.add_argument('--expected-commit', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    runtime = code_provenance()
    if runtime['dirty'] or runtime['commit'] != args.expected_commit:
        raise ValueError('Use the requested clean frozen implementation via PYTHONPATH')
    if args.output.exists():
        raise FileExistsError('Preserve previous outputs; choose a new directory')
    args.output.mkdir(parents=True)
    result = build(args.audit, args.mode, args.strategies)
    with (args.output/'decomposition.json').open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'contexts': len(result['contexts']), 'requests': len(result['requests']), 'skipped': len(result['skipped'])}))


if __name__ == '__main__':
    main()
