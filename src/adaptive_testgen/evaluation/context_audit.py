"""Audit recorded payloads against exact checkpoint prompt reconstructions; no API calls."""
from __future__ import annotations

import ast
import csv
import io
import json
import math
import textwrap
import tokenize
from collections import Counter
from hashlib import sha256
from pathlib import Path
from typing import Any

import tiktoken

from adaptive_testgen.context.targets import render_targets
from adaptive_testgen.schema import Coverage


def sizes(text: str, encoding: Any) -> dict[str, int]:
    return {"bytes": len(text.encode()), "local_tokens": len(encoding.encode(text, disallowed_special=()))}


def dependency_text(context: dict[str, Any]) -> str:
    dependencies = context["dependencies"]
    encoding = dependencies.get("encoding", "spaced_json_v1")
    if encoding not in {"spaced_json_v1", "compact_json_v1"}:
        raise ValueError(f"Unknown dependency prompt encoding: {encoding}")
    return json.dumps({"summary_kind": "extractive_ast", "mode": dependencies["mode"],
                       "records": [{k: v for k, v in record.items() if k != "source"}
                                   for record in dependencies["records"]],
                       "missing": dependencies["missing"]}, sort_keys=True,
                      separators=(",", ":") if encoding == "compact_json_v1" else (", ", ": "))


def reconstruct(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Exact historical prompt format using saved active-target coordinates."""
    config = state["config"]
    snapshots = [state["initial_coverage"], *[c["coverage_after"] for c in state["candidates"] if c["accepted"]]]
    rounds = [0, *[c["round"] + 1 for c in state["candidates"] if c["accepted"]]]
    module = config.get("module_name") or config["target_file"].removeprefix("src/").removesuffix(".py").replace("/", ".")
    module = module.removesuffix(".__init__")
    output: list[dict[str, Any]] = []
    for index, context in enumerate(state["contexts"]):
        explicit = config.get('criterion_policy') == 'branch_focus'
        generation_round = rounds[index] if index < len(rounds) else None
        snapshot = snapshots[index] if index < len(snapshots) else None
        if explicit:
            generation_round = context.get('generation_round')
            if (type(generation_round) is not int or not 0 <= generation_round <= len(state['candidates'])
                    or output and generation_round < output[-1]['generation_round']):
                raise ValueError('Focused context requires an explicit generation round')
            preceding = [c for c in state['candidates'] if c['round'] < generation_round]
            expected = preceding[-1]['coverage_after'] if preceding else state['initial_coverage']
            snapshot = context.get('coverage_snapshot')
            if not isinstance(snapshot, dict) or Coverage.from_dict(snapshot).to_dict() != Coverage.from_dict(expected).to_dict():
                raise ValueError('Focused context coverage differs from candidate chronology')
            if 'requested_targets' not in context:
                raise ValueError('Focused context requires explicit requested targets')
        view = context["view"]
        support = view.get("metadata", {}).get("support_context", "")
        dependencies = dependency_text(context)
        content = None
        if snapshot is not None:
            missing = {t for t in Coverage.from_dict(snapshot).missing if t.path == config["target_file"]}
            if explicit:
                selected = Coverage.from_dict({'universe': context['requested_targets'], 'covered': []}).universe
                if not selected <= missing:
                    raise ValueError('Focused targets are not a subset of the original missing universe')
                missing = selected
            selection = context.get("active_target", {})
            qualname = selection.get("qualname", config.get("qualname"))
            if qualname is not None and config.get("qualname") is None:
                if "start_line" not in selection or "end_line" not in selection:
                    output.append({"index": index, "generation_round": generation_round,
                                   "content": None, "support": support, "source": view["text"],
                                   "dependency": dependencies, "view": view, "dependency_literal_evidence": dependency_literals(context)})
                    continue
                scoped_missing = {t for t in missing if selection["start_line"] <= t.line <= selection["end_line"]}
                if explicit and scoped_missing != missing:
                    raise ValueError('Focused targets escape the recorded callable scope')
                missing = scoped_missing
            targets = Coverage(missing).to_dict()["universe"]
            target_text = (render_targets(missing, config["target_file"], anchors=context["target_anchors"])
                           if context.get("target_encoding") == "compact_v3_anchors"
                           else render_targets(missing, config["target_file"])
                           if context.get("target_encoding") == "compact_v2"
                           else json.dumps(targets))
            content = (f"Module: {module}\nTarget: {qualname or '<module>'}\n"
                       f"Remaining original targets: {target_text}\n"
                       f"Module/class support:\n{support}\nSource view:\n{view['text']}\nDependency summary:\n{dependencies}")
        output.append({"index": index, "generation_round": generation_round,
                       "content": content, "support": support, "source": view["text"],
                       "dependency": dependencies, "view": view, "dependency_literal_evidence": dependency_literals(context)})
    return output


def _duplicate_context_index(
    state: dict[str, Any], own: list[tuple[Path, dict[str, Any]]],
    accounts: dict[str, Any], ordinal: int, choices: list[int],
) -> int | None:
    """Require complete request inventory and agreeing call-count/time event boundaries.

    Only reset histories qualify. Retained-history duplicate occurrences need a
    separate event model. Missing, tied, nonfinite or contradictory evidence abstains.
    """
    if state["config"].get("history") != "reset":
        return None
    ids = [record["request_id"] for _, record in own]
    run_accounts = {key: row for key, row in accounts.items() if row.get("run_id") == state["run_id"]}
    if len(set(ids)) != len(ids) or set(ids) != set(run_accounts):
        return None

    def number(value: Any) -> bool:
        return type(value) in (int, float) and math.isfinite(value)

    started = state.get("started_at")
    times = [run_accounts[key].get("started_at") for key in ids]
    if not number(started) or not all(number(value) for value in times):
        return None
    if any(value < started for value in times) or any(a >= b for a, b in zip(times, times[1:], strict=False)):
        return None
    accepted = []
    focused = state['config'].get('criterion_policy') == 'branch_focus'
    context_rounds = [c.get('generation_round') for c in state['contexts']] if focused else []
    if focused and (not context_rounds or context_rounds[0] != 0
                    or any(type(r) is not int for r in context_rounds)
                    or any(a >= b for a, b in zip(context_rounds, context_rounds[1:], strict=False))):
        return None
    prior_calls, prior_elapsed = 0, -1.0
    for candidate in state.get("candidates", []):
        calls = candidate.get("budget_after", {}).get("calls")
        elapsed = candidate.get("elapsed")
        if (type(calls) is not int or not 1 <= calls <= len(ids) or calls < prior_calls
                or not number(elapsed) or elapsed <= prior_elapsed):
            return None
        # Every candidate completion falls after its consumed requests and before
        # the next one. This verifies event ordinals independently of prompt bytes.
        boundary = started + elapsed
        if times[calls - 1] >= boundary - 1e-6:
            return None
        if calls < len(times) and times[calls] <= boundary + 1e-6:
            return None
        prior_calls, prior_elapsed = calls, elapsed
        if ((focused and candidate.get('round', -2) + 1 in context_rounds[1:])
                or not focused and candidate.get("accepted")):
            accepted.append((calls, boundary))
    if len(state["contexts"]) != len(accepted) + 1:
        return None
    by_calls = sum(calls <= ordinal for calls, _ in accepted)
    by_time = sum(boundary < times[ordinal] for _, boundary in accepted)
    if by_calls != by_time or by_calls not in choices:
        return None
    return by_calls


def source_features(text: str) -> dict[str, Any]:
    """Lexical evidence only; excerpts may intentionally be non-executable Python."""
    literals = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.STRING:
                try:
                    value = ast.literal_eval(token.string)
                except (ValueError, SyntaxError):
                    continue
                if isinstance(value, (str, bytes)) and len(value) >= 256:
                    literals.append({"line": token.start[0], "literal_bytes": len(token.string.encode()),
                                     "value_length": len(value), "sha256": sha256(token.string.encode()).hexdigest()})
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return {"constructor_definitions": text.count("def __init__("), "large_literals": literals}


def dependency_literals(context: dict[str, Any]) -> list[dict[str, Any]]:
    records = []
    for record in context["dependencies"]["records"]:
        docstrings: set[str] = set()
        try:
            tree = ast.parse(textwrap.dedent(record.get("source", "")))
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
                    value = ast.get_docstring(node, clean=False)
                    if value is not None:
                        docstrings.add(value)
        except SyntaxError:
            pass
        for literal in record.get("constants", []):
            try:
                value = ast.literal_eval(literal)
            except (ValueError, SyntaxError):
                continue
            if isinstance(value, str) and len(value) >= 256:
                records.append({"symbol": record["symbol"], "value_length": len(value),
                                "literal_bytes": len(literal.encode()), "is_exact_source_docstring": value in docstrings,
                                "sha256": sha256(literal.encode()).hexdigest()})
    return records


def audit_sent_contexts(run_roots: list[Path], audit_dir: Path, ledger_path: Path) -> dict[str, Any]:
    encoding = tiktoken.get_encoding("o200k_base")
    ledger = json.loads(ledger_path.read_text())
    audits: dict[str, list[tuple[Path, dict[str, Any]]]] = {}
    for path in sorted(audit_dir.glob("*.json")):
        record = json.loads(path.read_text())
        audits.setdefault(record.get("run_id", ""), []).append((path, record))
    requests: list[dict[str, Any]] = []
    runs: list[dict[str, Any]] = []
    contexts: list[dict[str, Any]] = []
    seen: set[str] = set()
    full_references: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for root in run_roots:
        for checkpoint in sorted(root.glob("*/checkpoint.json")):
            state = json.loads(checkpoint.read_text())["state"]
            for index, context in enumerate(state["contexts"]):
                view = context["view"]
                if view["strategy"] == "full":
                    full_references.setdefault((view["source_hash"], view["text"]), []).append({"run_id": state["run_id"], "context_index": index})
    for root in run_roots:
        for checkpoint in sorted(root.glob("*/checkpoint.json")):
            state = json.loads(checkpoint.read_text())["state"]
            run_id = state["run_id"]
            if run_id in seen:
                raise ValueError(f"Duplicate run checkpoint: {run_id}")
            seen.add(run_id)
            config = state["config"]
            candidates = reconstruct(state)
            exact: dict[str, list[int]] = {}
            for candidate in candidates:
                if candidate["content"] is not None:
                    exact.setdefault(candidate["content"], []).append(candidate["index"])
            matched: Counter[int] = Counter()
            possible: set[int] = set()
            own = sorted(audits.get(run_id, []), key=lambda item: (ledger["requests"].get(item[1]["request_id"], {}).get("started_at", float("inf")), item[1]["request_id"]))
            missing_audits = [key for key, value in ledger["requests"].items() if value.get("run_id") == run_id and key not in {record["request_id"] for _, record in own}]
            for ordinal, (path, record) in enumerate(own):
                payload = record.get("request", {})
                messages = payload.get("input", [])
                if not isinstance(messages, list):
                    messages = []
                hits = []
                for position, message in enumerate(messages):
                    if message.get("role") == "user" and isinstance(message.get("content"), str):
                        indices = exact.get(message["content"], [])
                        if indices:
                            hits.append((position, indices))
                            if len(indices) == 1:
                                matched[indices[0]] += 1
                active_position, active_indices = hits[-1] if hits else (-1, [])
                active = candidates[active_indices[0]] if len(active_indices) == 1 else None
                original_active_indices = list(active_indices)
                chronology_index = None
                if len(active_indices) > 1 and len(hits) == 1:
                    chronology_index = _duplicate_context_index(
                        state, own, ledger["requests"], ordinal, active_indices,
                    )
                    if chronology_index is not None:
                        active = candidates[chronology_index]
                        hits[-1] = (active_position, [chronology_index])
                        matched[chronology_index] += 1
                # Only unresolved occurrences imply possible context use. A later
                # byte-identical rotation may consume a cached response without
                # ever being sent; chronology has already ruled it out above.
                for _, indices in hits:
                    if len(indices) > 1:
                        possible.update(indices)
                # Mutually exclusive components: last exact prompt is current; older prompts are history.
                parts = {name: "" for name in ("source", "support", "dependency", "scaffolding", "history", "tool", "system", "unknown")}
                for position, message in enumerate(messages):
                    content = message.get("content")
                    text = content if isinstance(content, str) else json.dumps(message, sort_keys=True)
                    if position == active_position and active:
                        for name in ("source", "support", "dependency"):
                            parts[name] = active[name]
                        # No heuristic slicing: entire prompt equality proved each concatenated segment.
                        parts["scaffolding"] = text[:text.index("Module/class support:\n")] + "Module/class support:\n\nSource view:\n\nDependency summary:\n"
                    elif message.get("role") == "system":
                        parts["system"] += text
                    elif message.get("type") in {"function_call", "function_call_output"} or message.get("role") == "tool":
                        parts["tool"] += text
                    elif active and position > active_position or message.get("role") in {"user", "assistant"} and active:
                        parts["history"] += text
                    else:
                        parts["unknown"] += text
                request_id = record["request_id"]
                account = ledger["requests"].get(request_id, {})
                usage = record.get("usage") or account.get("usage") or {}
                row: dict[str, Any] = {"run_id": run_id, "request_id": request_id, "ordinal": ordinal,
                       "request_status": record.get("status"), "ledger_status": account.get("status"),
                       "request_path": str(path), "request_sha256": sha256(path.read_bytes()).hexdigest(),
                       "payload_sha256": sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(),
                       "operation_id": record.get("operation_id"), "attempt": record.get("attempt"),
                       "purpose": record.get("purpose"), "strategy": config["strategy"], "history_policy": config["history"],
                       "target_file": config["target_file"], "qualname": config.get("qualname"),
                       "match_status": "exact_unique" if active else "ambiguous" if hits else "unmatched",
                       "match_resolution": ("context_event_chronology" if state['config'].get('criterion_policy') == 'branch_focus' else "accepted_event_chronology") if chronology_index is not None else "unique_prompt_bytes" if active else None,
                       "context_resolution": {"method": "candidate_call_and_time_boundaries_v1", "original_indices": original_active_indices} if chronology_index is not None else None,
                       "context_indices_in_history": [indices for _, indices in hits],
                       "active_context_index": active["index"] if active else None,
                       "context_creation_round": active["generation_round"] if active else None,
                       "session_from_context_sequence": active["index"] if active and config["history"] == "reset" else 0 if active else None,
                       "checkpoint_messages_equal": messages == state["messages"],
                       "actual_api_input_tokens": usage.get("input_tokens"), "cached_input_tokens": usage.get("cached_tokens"),
                       "actual_usd": account.get("actual_usd"), "ledger_run_matches": account.get("run_id") == run_id,
                       "serialized_input": sizes(json.dumps(messages, sort_keys=True), encoding),
                       "components": {name: sizes(text, encoding) for name, text in parts.items()}}
                if active:
                    view = active["view"]
                    first = candidates[0]
                    first_tokens = sizes(first["source"], encoding)["local_tokens"]
                    row.update(actual_view_strategy=view["strategy"], fallback_reason=view.get("fallback_reason"),
                               source_lines=len(view.get("retained_lines", [])), source_text_lines=len(active["source"].splitlines()),
                               first_source_lines=len(first["view"].get("retained_lines", [])),
                               source_token_retention_ratio=sizes(active["source"], encoding)["local_tokens"] / first_tokens if first_tokens else None,
                               source_line_retention_ratio=len(view.get("retained_lines", [])) / len(first["view"].get("retained_lines", [])) if first["view"].get("retained_lines") else None,
                               source_features=source_features(parts["source"]), support_features=source_features(parts["support"]),
                               exact_full_view_references=full_references.get((view["source_hash"], view["text"]), []),
                               dependency_literal_evidence=active.get("dependency_literal_evidence", []),
                               historical_prompt_occurrences=sum(position < active_position for position, _ in hits),
                               historical_support_tokens=sum(sizes(candidates[indices[0]]["support"], encoding)["local_tokens"] for position, indices in hits if position < active_position and len(indices) == 1),
                               support_repeats_target_source=bool(parts["source"] and parts["source"] in parts["support"]))
                requests.append(row)
            unmatched_requests = any(row["run_id"] == run_id and row["match_status"] == "unmatched" for row in requests)
            for candidate in candidates:
                index = candidate["index"]
                status = "sent_exact" if matched[index] else "ambiguous_sent" if index in possible else "unknown_missing_request_audit" if missing_audits else "unknown_unmatched_request" if unmatched_requests else "constructed_not_sent" if candidate["content"] is not None else "unknown_reconstruction"
                contexts.append({"run_id": run_id, "context_index": index, "creation_round": candidate["generation_round"],
                                 "status": status, "exact_occurrences": matched[index],
                                 "strategy": candidate["view"]["strategy"], "fallback_reason": candidate["view"].get("fallback_reason"),
                                 "source_lines": len(candidate["view"].get("retained_lines", [])),
                                 "source": sizes(candidate["source"], encoding), "support": sizes(candidate["support"], encoding)})
            own_rows = [row for row in requests if row["run_id"] == run_id]
            runs.append({"run_id": run_id, "root": str(root), "checkpoint": str(checkpoint),
                         "checkpoint_sha256": sha256(checkpoint.read_bytes()).hexdigest(),
                         "strategy": config["strategy"], "history": config["history"], "dependencies": config["dependencies"],
                         "qualname": config.get("qualname"), "target_file": config["target_file"],
                         "request_count": len(own), "constructed_contexts": len(candidates),
                         "uniquely_sent_contexts": len(matched), "missing_request_audits": missing_audits,
                         "actual_api_input_tokens": sum(row["actual_api_input_tokens"] or 0 for row in own_rows),
                         "unknown_usage_requests": sum(row["actual_api_input_tokens"] is None for row in own_rows),
                         "component_local_tokens": {name: sum(row["components"][name]["local_tokens"] for row in own_rows) for name in ("source", "support", "dependency", "history", "tool", "system", "scaffolding", "unknown")}})
    return {"schema_version": 1, "paid_calls": 0, "encoding": "o200k_base",
            "measurement_note": "Local tokens are component estimates, not provider billing; independently tokenized component totals need not equal serialized payload tokens. Exact equality uses frozen historical prompt format and saved active-target coordinates. Request ordinal is not generation round. Reset sessions follow explicit focused-context events or historical accepted-context sequence; retain session remains zero.",
            "ledger_path": str(ledger_path), "ledger_sha256": sha256(ledger_path.read_bytes()).hexdigest(),
            "summary": {"runs": len(runs), "requests": len(requests), "matches": dict(Counter(row["match_status"] for row in requests)),
                        "contexts": dict(Counter(row["status"] for row in contexts)),
                        "actual_sent_fallbacks": dict(Counter(str(row.get("fallback_reason")) for row in requests if row.get("fallback_reason"))),
                        "requests_missing_audits": sum(len(row["missing_request_audits"]) for row in runs)},
            "runs": runs, "requests": requests, "contexts": contexts}


def write_audit(report: dict[str, Any], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=False)
    (output / "audit.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    (output / "summary.json").write_text(json.dumps(report["summary"], indent=2, sort_keys=True) + "\n")
    for name in ("runs", "requests", "contexts"):
        rows = report[name]
        columns = sorted({key for row in rows for key in row})
        with (output / f"{name}.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            for row in rows:
                writer.writerow({key: json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else value for key, value in row.items()})
