#!/usr/bin/env python
"""Reconcile a code-elimination pilot, accounting and exactly sent contexts offline."""
from __future__ import annotations

import argparse
import copy
import importlib.util
import inspect
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import mean, stdev
from typing import Any

import tiktoken

from adaptive_testgen.context import build_context
from adaptive_testgen.evaluation import build_report, write_report
from adaptive_testgen.evaluation.context_audit import audit_sent_contexts, reconstruct, write_audit
from adaptive_testgen.generation.engine import RunConfig, config_dict
from adaptive_testgen.schema import Coverage, stable_hash


def decode_target_payload(text: str) -> list[dict[str, Any]]:
    """Historical list and compact-v2 dict; works with frozen old core imports."""
    value = json.loads(text)
    if isinstance(value, list):
        return value
    return ([{"path": value["path"], "line": line, "end": None} for line in value["lines"]]
            + [{"path": value["path"], "line": line, "end": end} for line, end in value["branches"]])


def spending(ledger: dict[str, Any], run_ids: set[str]) -> dict[str, Any]:
    records = [row for row in ledger['requests'].values() if row.get('run_id') in run_ids]
    charged = [row for row in records if row.get('actual_usd') is not None]
    unsettled = [row for row in records if row['status'] in {'unknown', 'pending'}]
    usage = [row['usage'] for row in records if row.get('usage') is not None]
    return {'request_count': len(records), 'status_counts': dict(Counter(row['status'] for row in records)),
            'settled_actual_usd': sum(row['actual_usd'] for row in charged),
            'unknown_pending_reserved_usd': sum(row.get('reserved_usd', 0) for row in unsettled),
            'unknown_pending_request_count': len(unsettled),
            'usage_observed_request_count': len(usage), 'usage_missing_request_count': len(records) - len(usage),
            'registered_run_count': len(run_ids & set(ledger.get('runs', {}))),
            'unregistered_run_ids': sorted(run_ids - set(ledger.get('runs', {}))),
            'known_usage': {key: sum(row.get(key, 0) for row in usage) for key in
                            ('input_tokens', 'output_tokens', 'cached_tokens', 'cache_write_tokens', 'reasoning_tokens')},
            'note': 'Known input tokens include cached input; cache tokens are not added again. Unknown reservations are bounds, not charged cost. Missing usage is not zero.'}


def descriptive(rows: list[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row['project'], row['target_file'], row['variant']['strategy'])].append(row)
    module_rows = []
    for key, members in sorted(groups.items()):
        record: dict[str, Any] = dict(zip(('project', 'module', 'strategy'), key, strict=True))
        record['run_ids'] = [row['run_id'] for row in members]
        record['repeats'] = [row['repeat'] for row in members]
        record['result_count'] = len(members)
        record['invalid_result_count'] = sum(not row['valid'] for row in members)
        for kind in ('line', 'branch'):
            values = [row[kind]['rate'] for row in members if row[kind]['rate'] is not None]
            record[kind] = {'n': len(values), 'mean': mean(values) if values else None,
                            'sample_sd': stdev(values) if len(values) > 1 else None,
                            'observations': [{'run_id': row['run_id'], 'repeat': row['repeat'],
                                              'value': row[kind]['rate'], 'na_reason': row[kind]['na_reason']} for row in members]}
        module_rows.append(record)
    pairs = []
    by_task: dict[tuple[Any, ...], dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        pair_key = (row['project'], row['target_file'], row['qualname'], row['repeat'], row['budget'], row['protocol_id'])
        strategy = row['variant']['strategy']
        if strategy in by_task[pair_key]:
            raise ValueError(f'Duplicate strategy within paired task: {pair_key}')
        by_task[pair_key][strategy] = row
    for pair_key, variants in sorted(by_task.items(), key=lambda item: str(item[0])):
        for strategy, row in sorted(variants.items()):
            if strategy == 'full':
                continue
            baseline = variants.get('full')
            pair = {'project': pair_key[0], 'module': pair_key[1], 'repeat': pair_key[3], 'strategy': strategy,
                    'run_id': row['run_id'], 'full_run_id': baseline['run_id'] if baseline else None}
            for kind in ('line', 'branch'):
                a, b = row[kind]['rate'], baseline[kind]['rate'] if baseline else None
                pair[f'{kind}_difference'] = a - b if a is not None and b is not None else None
            pair['na_reason'] = 'missing_full_result' if baseline is None else None
            pairs.append(pair)
    strategies = []
    for strategy in sorted({row['strategy'] for row in module_rows}):
        members = [row for row in module_rows if row['strategy'] == strategy]
        strategies.append({'strategy': strategy, 'observed_module_count': len(members),
                           'mean_module_line_coverage': mean([row['line']['mean'] for row in members if row['line']['mean'] is not None]) if any(row['line']['mean'] is not None for row in members) else None,
                           'mean_module_branch_coverage': mean([row['branch']['mean'] for row in members if row['branch']['mean'] is not None]) if any(row['branch']['mean'] is not None for row in members) else None})
    return {'module_repeat_descriptives': module_rows, 'strategy_module_means': strategies,
            'paired_full_differences': pairs,
            'inference_scope': 'Descriptive evidence on the fixed protocol sample; study role comes from the named protocol. These summaries alone do not establish statistical superiority.'}


def module_reduction_summary(rows: list[dict[str, Any]], modules: list[str]) -> dict[str, Any]:
    """Show every prespecified descriptive weighting, including absent opportunities."""
    values = []
    for phase in ("all", "initial", "after_gain", "after_rotation", "postgain"):
        for weighting in ("context_occurrence", "unique_source_state", "active_request"):
            for strategy in ("full", "cfg", "legacy_backward", "adaptive"):
                for module_name in modules:
                    selected = [row for row in rows if row["strategy"] == strategy and row["module"] == module_name and (phase == "all" or row["phase"] == phase or phase == "postgain" and row["phase"] in {"after_gain", "after_rotation"})]
                    if weighting == "unique_source_state":
                        selected = list({row["state_key"]: row for row in selected}.values())
                    weights = [row["active_request_count"] if weighting == "active_request" else 1 for row in selected]
                    full_source = sum((row["source_tokens"] / row["source_token_retention_ratio"] if row["source_token_retention_ratio"] else 0) * weight for row, weight in zip(selected, weights, strict=True))
                    own_source = sum(row["source_tokens"] * weight for row, weight in zip(selected, weights, strict=True))
                    full_prompt = sum(row["full_common_prompt_tokens"] * weight for row, weight in zip(selected, weights, strict=True))
                    own_prompt = sum(row["common_prompt_tokens"] * weight for row, weight in zip(selected, weights, strict=True))
                    classified = [row for row in selected if 'statement_counts' in row]
                    genuine = [row for row in classified if row['statement_counts']['deleted_original_statement_heads'] > 0]
                    formatting_only = [row for row in classified
                                       if row['statement_counts']['deleted_original_statement_heads'] == 0
                                       and row['source_token_retention_ratio'] < 1]
                    values.append({"phase": phase, "weighting": weighting, "strategy": strategy, "module": module_name,
                                   "eligible_context_count": len(selected), "weight_total": sum(weights),
                                   "statement_classified_context_count": len(classified),
                                   "genuine_statement_deletion_context_count": len(genuine),
                                   "shorter_without_statement_deletion_context_count": len(formatting_only),
                                   "source_ratio_of_sums": own_source / full_source if full_source else None,
                                   "common_user_prompt_ratio_of_sums": own_prompt / full_prompt if full_prompt and weighting != "unique_source_state" else None,
                                   "na_reason": "no_observed_postgain_opportunity" if not selected and phase in {"after_gain", "after_rotation", "postgain"} else "no_observed_sent_context" if not selected else None})
    macro = []
    for phase in ("all", "initial", "after_gain", "after_rotation", "postgain"):
        for weighting in ("context_occurrence", "unique_source_state", "active_request"):
            for strategy in ("full", "cfg", "legacy_backward", "adaptive"):
                selected = [row for row in values if (row["phase"], row["weighting"], row["strategy"]) == (phase, weighting, strategy)]
                record = {"phase": phase, "weighting": weighting, "strategy": strategy,
                          "total_modules": len(modules), "eligible_modules": sum(row["source_ratio_of_sums"] is not None for row in selected)}
                for metric in ("source_ratio_of_sums", "common_user_prompt_ratio_of_sums"):
                    observed = [row[metric] for row in selected if row[metric] is not None]
                    record["macro_" + metric] = mean(observed) if observed else None
                macro.append(record)
    return {"module_ratios": values, "module_macro_ratios": macro,
            "note": "Common user prompt excludes system/history/tools. Unique source-state prompt averages are NA because support/dependencies can differ. No weighting is selected based on outcome."}


def complete_request_counterfactual(sent: dict[str, Any]) -> list[dict[str, Any]]:
    """Replace only the exactly linked active source view in complete saved API payloads."""
    encoding = tiktoken.get_encoding("o200k_base")
    checkpoints = {row["run_id"]: json.loads(Path(row["checkpoint"]).read_text())["state"] for row in sent["runs"]}
    output = []
    for request in sent["requests"]:
        if request["match_status"] != "exact_unique":
            output.append({"request_id": request["request_id"], "status": "unknown_prompt_linkage"})
            continue
        state = checkpoints[request["run_id"]]
        context = reconstruct(state)[request["active_context_index"]]
        original = context["content"]
        payload = json.loads(Path(request["request_path"]).read_text())["request"]
        positions = [index for index, item in enumerate(payload["input"]) if item.get("role") == "user" and item.get("content") == original]
        if not positions:
            raise ValueError("Previously exact request linkage changed")
        position = positions[-1]
        delimiter = f"Module/class support:\n{context['support']}\nSource view:\n"
        prefix, marker, tail = original.partition(delimiter)
        if not marker or tail != context["source"] + "\nDependency summary:\n" + context["dependency"]:
            raise ValueError("Source component boundary changed")
        config = state["config"]
        target_json = original.split("Remaining original targets: ", 1)[1].split("\nModule/class support:", 1)[0]
        missing = Coverage.from_dict({"universe": decode_target_payload(target_json), "covered": []}).universe
        saved = state["contexts"][request["active_context_index"]]
        qualname = saved.get("active_target", {}).get("qualname", config.get("qualname"))
        source = (Path(config["project_root"]) / config["target_file"]).read_text()
        if sha256(source.encode()).hexdigest() != saved["view"]["source_hash"]:
            raise ValueError("Changed original source")
        measured = {}
        actual_tokens = len(encoding.encode(json.dumps(payload, sort_keys=True), disallowed_special=()))
        for strategy in ("full", "cfg", "legacy_backward", "adaptive"):
            view = build_context(source, qualname, missing, strategy, path=config["target_file"])
            proposed = copy.deepcopy(payload)
            proposed["input"][position]["content"] = prefix + delimiter + view.text + "\nDependency summary:\n" + context["dependency"]
            measured[strategy] = len(encoding.encode(json.dumps(proposed, sort_keys=True), disallowed_special=()))
        for strategy, tokens in measured.items():
            output.append({"request_id": request["request_id"], "run_id": request["run_id"],
                           "module": config["target_file"], "phase": "after_rotation" if saved.get("reason") == "criterion_rotation" else "initial" if request["active_context_index"] == 0 else "after_gain",
                           "strategy": strategy, "status": "exact_active_source_substitution",
                           "actual_serialized_payload_tokens": actual_tokens,
                           "counterfactual_serialized_payload_tokens": tokens,
                           "full_source_serialized_payload_tokens": measured["full"],
                           "local_token_delta_vs_full": tokens - measured["full"],
                           "ratio_vs_full": tokens / measured["full"] if measured["full"] else None})
    return output


def request_diagnostics(sent: dict[str, Any]) -> list[dict[str, Any]]:
    records = []
    for strategy in sorted({row["strategy"] for row in sent["runs"]}):
        for name in sorted({row["target_file"] for row in sent["runs"]}):
            runs = [row for row in sent["runs"] if row["strategy"] == strategy and row["target_file"] == name]
            ids = {row["run_id"] for row in runs}
            requests = [row for row in sent["requests"] if row["run_id"] in ids]
            candidates = []
            stops = []
            for row in runs:
                state = json.loads(Path(row["checkpoint"]).read_text())["state"]
                candidates.extend(state["candidates"])
                stops.append((state.get("result") or {}).get("stop_reason"))
            records.append({"strategy": strategy, "module": name, "requests": len(requests),
                            "purpose": dict(Counter(row["purpose"] for row in requests)),
                            "attempt": dict(Counter(row["attempt"] for row in requests)),
                            "request_status": dict(Counter(row["request_status"] for row in requests)),
                            "candidate_count": len(candidates), "accepted_candidates": sum(row["accepted"] for row in candidates),
                            "candidate_outcomes": dict(Counter(row["outcome"] for row in candidates)),
                            "stop_reasons": dict(Counter(stops))})
    return records


def run_analysis(protocol_path: Path, results: Path, ledger_path: Path, audit_dir: Path,
                 output: Path, allow_incomplete: bool = False, compare: bool = True,
                 generation_results: Path | None = None) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(f'Preserve prior output: {output}')
    protocol = json.loads(protocol_path.read_text())
    configs = {stable_hash(config_dict(RunConfig(**row)))[:24]: row for row in protocol['runs']}
    if len(configs) != len(protocol['runs']):
        raise ValueError('Duplicate expected run identity')
    expected = set(configs)
    generation_results = generation_results or results
    status_path = generation_results / 'batch-status.json'
    statuses = json.loads(status_path.read_text()) if status_path.exists() else []
    terminal = {row['task_id'] for row in statuses if row['status'] in {'completed', 'failed', 'cancelled'}}
    if terminal != expected and not allow_incomplete:
        raise ValueError('Batch is not terminal for every expected run; use --allow-incomplete for explicitly partial evidence')
    paths = sorted(results.glob('*/result.json'))
    if not paths:
        raise ValueError('No completed result files; preserve batch/ledger evidence and analyze after at least one result exists')
    report_paths: list[str | Path] = list(paths)
    report = build_report(report_paths, ledger_paths=(ledger_path,), expected_run_ids=sorted(expected),
                          batch_status_paths=(status_path,) if status_path.exists() else ())
    if report['completion']['unexpected_result_run_ids']:
        raise ValueError('Unexpected results in pilot directory')
    ledger_bytes = ledger_path.read_bytes()
    ledger = json.loads(ledger_bytes)
    result_records = [json.loads(path.read_text()) for path in paths]
    measurement_schemas = {
        record.get('measurement_schema')
        or (record.get('final_execution') or {}).get('details', {}).get('measurement_schema')
        or 'unrecorded'
        for record in result_records
    }
    summary = {'protocol_path': str(protocol_path), 'protocol_sha256': sha256(protocol_path.read_bytes()).hexdigest(),
               'generation_results': str(generation_results), 'measurement_results': str(results),
               'protocol_scope': json.loads(protocol_path.read_text()).get('scope'),
               'measurement_schemas': sorted(measurement_schemas),
               'expected_runs': len(expected), 'observed_results': len(report['runs']),
               'evaluated_context_implementation': str(Path(inspect.getfile(build_context)).resolve()),
               'terminal_tasks': len(terminal), 'partial': terminal != expected,
               'completion': report['completion'], 'stop_reasons': dict(Counter(row['stop_reason'] for row in report['runs'])),
               'ledger_sha256': sha256(ledger_bytes).hexdigest(), 'campaign_spending': spending(ledger, expected),
               'strategy_spending': {strategy: spending(ledger, {run_id for run_id, config in configs.items() if config['strategy'] == strategy}) for strategy in sorted({config['strategy'] for config in configs.values()})},
               **descriptive(report['runs'])}
    output.mkdir(parents=True, exist_ok=False)
    # Snapshot read-only accounting so later runs cannot change this report's totals.
    snapshot = output / 'ledger-snapshot.json'
    snapshot.write_bytes(ledger_bytes)
    write_report(report, output / 'metrics', plots=True)
    sent = audit_sent_contexts([generation_results], audit_dir, snapshot)
    write_audit(sent, output / 'sent-contexts')
    summary['sent_contexts'] = sent['summary']
    summary['request_count_diagnostics'] = request_diagnostics(sent)
    summary['sent_context_components_local_tokens'] = {key: sum(row['components'][key]['local_tokens'] for row in sent['requests']) for key in ('source', 'support', 'dependency', 'scaffolding', 'history', 'tool', 'system', 'unknown')}
    if compare:
        spec = importlib.util.spec_from_file_location('elimination_comparison', Path(__file__).with_name('compare-elimination.py'))
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        comparison = module.build_comparison(output / 'sent-contexts/audit.json')
        module.write_comparison(comparison, output / 'same-state-comparison')
        summary['reduction_weightings'] = module_reduction_summary(comparison['rows'], sorted({config['target_file'] for config in configs.values()}))
        summary['reduction_state_populations'] = {
            origin: module_reduction_summary(
                [row for row in comparison['rows'] if row['original_strategy'] == origin],
                sorted({config['target_file'] for config in configs.values()}),
            ) for origin in ('full', 'cfg', 'legacy_backward', 'adaptive')
        }
        complete = complete_request_counterfactual(sent)
        (output / 'complete-request-counterfactual.json').write_text(json.dumps(complete, indent=2, sort_keys=True) + '\n')
        summary['complete_request_counterfactual_scope'] = 'Complete serialized request JSON with only active source view substituted; all other messages and tool schema preserved. Local encoding deltas are not provider usage or billing. Weight definitions follow the named protocol; the historical v2 post-launch clarification remains documented separately.'
        summary['complete_request_ratios'] = []
        for strategy in ('full', 'cfg', 'legacy_backward', 'adaptive'):
            for phase in ('all', 'initial', 'after_gain', 'after_rotation', 'postgain'):
                module_ratios = []
                for name in sorted({config['target_file'] for config in configs.values()}):
                    items = [row for row in complete if row.get('strategy') == strategy and row['module'] == name and (phase == 'all' or row['phase'] == phase or phase == 'postgain' and row['phase'] in {'after_gain', 'after_rotation'})]
                    denominator = sum(row['full_source_serialized_payload_tokens'] for row in items)
                    module_ratios.append({'module': name, 'requests': len(items), 'ratio_of_sums': sum(row['counterfactual_serialized_payload_tokens'] for row in items) / denominator if denominator else None})
                observed = [row['ratio_of_sums'] for row in module_ratios if row['ratio_of_sums'] is not None]
                summary['complete_request_ratios'].append({'strategy': strategy, 'phase': phase, 'module_ratios': module_ratios, 'eligible_modules': len(observed), 'macro_ratio': mean(observed) if observed else None})
        summary['same_state_comparison'] = {'sent_context_count': comparison['sent_context_count'],
                                            'source_state_count': comparison['source_state_count'],
                                            'summary': comparison['summary'],
                                            'interpretation': 'Counterfactual source reconstruction at observed states, not observed API spending or generation performance.'}
    (output / 'analysis.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', type=Path, default=Path('configs/module-elimination-dev-v2.json'))
    parser.add_argument('--results', type=Path, default=Path('artifacts/module-elimination-dev-v2'))
    parser.add_argument('--generation-results', type=Path, help='Original checkpoints/status when results are canonical derived evaluations')
    parser.add_argument('--ledger', type=Path, default=Path('artifacts/api-budget.json'))
    parser.add_argument('--audit-dir', type=Path, default=Path('artifacts/api-calls'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--allow-incomplete', action='store_true')
    parser.add_argument('--skip-comparison', action='store_true')
    args = parser.parse_args()
    result = run_analysis(args.protocol, args.results, args.ledger, args.audit_dir, args.output,
                          args.allow_incomplete, not args.skip_comparison, args.generation_results)
    print(json.dumps({key: result[key] for key in ('expected_runs', 'observed_results', 'partial', 'campaign_spending', 'sent_contexts')}, indent=2))


if __name__ == '__main__':
    main()
