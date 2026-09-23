#!/usr/bin/env python3
"""Fixed-pair source-presentation ablation. No statistical or acceptance gate implied.

Design: schema_version1, modules[{module_id,project_root,target_file,universe_sha256}],
repeat_ids, pairs[{module_id,repeat,reconstruct_run_id,prompt_only_run_id}]. CLI
requires hash-bound original checkpoints and an exact sent-context audit. Each arm
is adaptive; the sole configuration difference is source_presentation.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from fractions import Fraction
from pathlib import Path
from typing import Any

from adaptive_testgen.evaluation.branch_size import measure_branch_size
from adaptive_testgen.evaluation.context_audit import reconstruct
from adaptive_testgen.evaluation.paired_bounds import _classify, universe_hash
from adaptive_testgen.schema import ContextView, Coverage, stable_hash

ARMS = ("reconstruct", "prompt_only")


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_metrics(source: str, state: dict[str, Any], index: int) -> dict[str, Any]:
    """Actual source+anchor exposure on common module and separate focus universes."""
    saved = state["contexts"][index]
    view = ContextView(**saved["view"])
    config = state["config"]
    policy = config.get("source_presentation", "reconstruct")
    if policy == "prompt_only":
        require(
            view.text == source
            and saved.get("source_scope") == "module"
            and view.metadata.get("source_scope") == "module",
            "Prompt-only is not exact original module",
        )
    focus = saved.get("active_target", {}).get("qualname", config.get("qualname"))
    universe = Coverage.from_dict(state["initial_coverage"]).universe
    requested = Coverage.from_dict({"universe": saved["requested_targets"], "covered": []}).universe
    require(
        requested <= Coverage.from_dict(saved["coverage_snapshot"]).missing,
        "Invalid requested targets",
    )
    common = measure_branch_size(
        source,
        None,
        view,
        universe,
        requested,
        path=config["target_file"],
        anchors=saved.get("target_anchors"),
    )
    scoped = measure_branch_size(
        source,
        focus,
        view,
        universe,
        requested,
        path=config["target_file"],
        anchors=saved.get("target_anchors"),
    )
    support = view.metadata.get("support_context", "")
    support_map = view.metadata.get("support_line_map", [])
    require(
        isinstance(support_map, list) and len(support_map) == len(support.splitlines()),
        "Missing support source coordinates",
    )
    original_lines = source.splitlines()
    augmented = dict(saved.get("target_anchors") or {})
    for line, text in zip(support_map, support.splitlines(), strict=True):
        require(
            type(line) is int
            and 1 <= line <= len(original_lines)
            and text == original_lines[line - 1],
            "Support differs from original coordinate",
        )
        augmented[str(line)] = text
    common_support = measure_branch_size(
        source, None, view, universe, requested, path=config["target_file"], anchors=augmented
    )
    scoped_support = measure_branch_size(
        source, focus, view, universe, requested, path=config["target_file"], anchors=augmented
    )
    before = common["original"]["alternatives"]
    after = common["source_and_anchors"]["alternatives"]
    fb = scoped["original"]["alternatives"]
    fa = scoped["source_and_anchors"]["alternatives"]
    return {
        "source_presentation": policy,
        "active_qualname": focus,
        "source_scope": "module" if policy == "prompt_only" else "reconstructed_selection",
        "source_bytes": len(view.text.encode()),
        "source_lines": len(view.text.splitlines()),
        "full_module": common,
        "focused_callable": scoped,
        "full_module_with_shared_support": common_support,
        "focused_callable_with_shared_support": scoped_support,
        "support_restored_alternatives": common_support["source_and_anchors"]["alternatives"]
        - common["source_and_anchors"]["alternatives"],
        "dependency_scope_note": "Dependency snippets may expose further original or external branches. They are common at matched state, but not included in this source/anchor/support union; not complete-payload exposure.",
        "full_module_removed_alternatives": before - after,
        "within_focus_removed_alternatives": fb - fa,
        "outside_focus_removed_alternatives": (before - fb) - (after - fa),
        "scope_note": "Full-module omission includes callable selection; only focused-callable reduction isolates pruning within the current focus. Support/dependencies excluded from source+anchor metric.",
    }


def validate_account(audit: dict[str, Any], record: dict[str, Any], prices: dict[str, Any]) -> None:
    path = Path(__file__).with_name("compare-native-coverup.py")
    spec = importlib.util.spec_from_file_location("ablation_native_accounting", path)
    assert spec and spec.loader
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.validate_request_account(audit, record)
    payload = audit["request"]
    require(
        payload.get("model") == "gpt-6-luna"
        and payload.get("reasoning") == {"effort": "none"}
        and payload.get("max_output_tokens") == 2048,
        "Wrong actual model/output policy",
    )
    normal = payload.get("temperature") == 0 and "top_p" not in payload
    repair = payload.get("temperature") == 0.7 and payload.get("top_p") == 0.95
    require(normal or repair, "Wrong actual decoding policy")
    usage = record.get("usage")
    if usage is None:
        ib = len(json.dumps(payload, ensure_ascii=False).encode()) + 512
        require(record["reserved_tokens"] == ib + 2048, "Unknown token reservation mismatch")
        usd = (
            ib * max(prices["input_per_million"], prices["cache_write_per_million"])
            + 2048 * prices["output_per_million"]
        ) / 1e6
        require(
            math.isclose(usd, record["reserved_usd"], rel_tol=1e-12, abs_tol=1e-12),
            "Unknown dollar reservation mismatch",
        )
    else:
        cached, writes = usage.get("cached_tokens", 0), usage.get("cache_write_tokens", 0)
        usd = (
            (usage["input_tokens"] - cached - writes) * prices["input_per_million"]
            + cached * prices["cached_per_million"]
            + writes * prices["cache_write_per_million"]
            + usage["output_tokens"] * prices["output_per_million"]
        ) / 1e6
        require(
            math.isfinite(record["actual_usd"])
            and math.isclose(usd, record["actual_usd"], rel_tol=1e-12, abs_tol=1e-12),
            "Actual dollar/usage mismatch",
        )


def _usage(records: list[dict[str, Any]], raw: dict[str, Any]) -> dict[str, Any]:
    observed = [r for r in records if r.get("usage") is not None and r["status"] == "completed"]
    unknown = [r for r in records if r not in observed]
    upper = 0
    output_upper = 0
    for r in unknown:
        payload = raw[r["request_id"]]["request"]
        upper += len(json.dumps(payload, ensure_ascii=False).encode()) + 512
        output_upper += payload["max_output_tokens"]
    known = sum(r["usage"]["input_tokens"] for r in observed)
    return {
        "calls": len(records),
        "known_input_tokens": known,
        "input_token_interval": [known, known + upper],
        "unknown_input_bound": upper,
        "unknown_output_bound": output_upper,
        "total_token_interval": [
            known + sum(r["usage"]["output_tokens"] for r in observed),
            known + sum(r["usage"]["output_tokens"] for r in observed) + upper + output_upper,
        ],
        "cost_interval_usd": [
            sum(r["actual_usd"] for r in observed),
            sum(r["actual_usd"] for r in observed) + sum(r["reserved_usd"] for r in unknown),
        ],
        "unknown_requests": [r["request_id"] for r in unknown],
        "known_output_tokens": sum(r["usage"]["output_tokens"] for r in observed),
        "known_usd": sum(r["actual_usd"] for r in observed),
        "unknown_reserved_usd": sum(r["reserved_usd"] for r in unknown),
    }


def evaluate(
    design: dict[str, Any],
    results: dict[str, Any],
    checkpoints: dict[str, Any],
    ledger: dict[str, Any],
    audit: dict[str, Any],
    raw: dict[str, Any],
    sources: dict[str, str],
) -> dict[str, Any]:
    modules = {m["module_id"]: m for m in design["modules"]}
    repeats = design["repeat_ids"]
    pairs = design["pairs"]
    require(
        design["schema_version"] == 1 and len(modules) == len(design["modules"]) and bool(modules),
        "Invalid design modules",
    )
    require(
        repeats and all(type(r) is int for r in repeats) and len(set(repeats)) == len(repeats),
        "Invalid repeat design",
    )
    require(
        len(pairs) == len(modules) * len(repeats)
        and {(p["module_id"], p["repeat"]) for p in pairs}
        == {(m, r) for m in modules for r in repeats},
        "Incomplete fixed pairs",
    )
    ids = [p[a + "_run_id"] for p in pairs for a in ARMS]
    require(
        len(set(ids)) == len(ids) and set(ids) == set(results) == set(checkpoints),
        "Wrong result/checkpoint matrix",
    )
    accounts = {
        rid: {"request_id": rid, **row}
        for rid, row in ledger["requests"].items()
        if row["run_id"] in ids
    }
    require(set(accounts) == set(raw), "Raw request inventory differs from ledger")
    requests = {r["request_id"]: r for r in audit["requests"]}
    require(
        len(requests) == len(audit["requests"]) and set(requests) == set(accounts),
        "Audit request inventory differs",
    )
    issues = []
    usage = {}
    classifications = {}
    context_rows = []
    for rid, result in results.items():
        state = checkpoints[rid]["state"]
        config = result["config"]
        require(
            checkpoints[rid]["sha256"] == stable_hash(state)
            and state.get("result") == result
            and state["run_id"] == rid
            and state["config"] == config
            and state["fingerprints"] == result["fingerprints"],
            "Incomplete/mismatched checkpoint",
        )
        require(
            result["fingerprints"]["config"] == stable_hash(config)
            and stable_hash(config)[:24] == rid,
            "Config/run fingerprint mismatch",
        )
        require(
            config["strategy"] == "adaptive"
            and config.get("support_policy") == "shared_full"
            and config.get("qualname") is None,
            "Ablation requires adaptive module task/shared support",
        )
        module_id = config["project_root"] + "::" + config["target_file"]
        module = modules[module_id]
        require(
            universe_hash(result["initial_coverage"]) == module["universe_sha256"],
            "Wrong original preflight universe",
        )
        if "source_sha256" in module:
            require(
                module["source_sha256"] == hashlib.sha256(sources[module_id].encode()).hexdigest(),
                "Design source bytes changed",
            )
        if "canonical_environment_fingerprint" in module:
            require(
                result["fingerprints"]["environment"]
                == module["canonical_environment_fingerprint"],
                "Design environment differs",
            )
        if "source_inventory" in module:
            require(
                result["fingerprints"]["project"] == module["source_inventory"],
                "Design source inventory differs",
            )
        cell = {
            "adaptive_run_id": rid,
            "repeat": config["repeat"],
            "canonical_environment_fingerprint": result["fingerprints"]["environment"],
            "target_file": config["target_file"],
            "source_sha256": hashlib.sha256(sources[module_id].encode()).hexdigest(),
            "adaptive_empty_inventory_proof": {
                "policy": "checkpoint_empty_inventory_zero_v1",
                "checkpoint": {
                    "path": "caller_verified_checkpoint",
                    "sha256": stable_hash(checkpoints[rid]),
                },
                "envelope": checkpoints[rid],
            },
        }
        classification = _classify(
            result, "adaptive", cell, module, set(), "checkpoint_empty_inventory_zero_v1"
        )
        classifications[rid] = classification
        if not classification.startswith("valid"):
            issues.append({"run_id": rid, "reason": classification})
        own = [r for r in accounts.values() if r["run_id"] == rid]
        initial_records = []
        tail_records = []
        accepted = [c["round"] for c in result["candidates"] if c["accepted"]]
        first = min(accepted) if accepted else None
        last = max(accepted) if accepted else None
        history = reconstruct(state)
        for record in own:
            validate_account(raw[record["request_id"]], record, ledger["prices"])
            if record["status"] == "pending":
                issues.append(
                    {"request_id": record["request_id"], "reason": "pending_provider_request"}
                )
            q = requests[record["request_id"]]
            request = raw[record["request_id"]]
            require(
                request["run_id"] == q["run_id"] == rid
                and request["request_id"] == record["request_id"],
                "Request run mismatch",
            )
            if q["match_status"] != "exact_unique":
                issues.append(
                    {"request_id": record["request_id"], "reason": "ambiguous_source_attribution"}
                )
                continue
            idx = q["active_context_index"]
            context = history[idx]
            require(
                context["content"] is not None
                and any(
                    m.get("role") == "user" and m.get("content") == context["content"]
                    for m in request["request"]["input"]
                ),
                "Active source prompt absent from actual request",
            )
            generation_round = context["generation_round"]
            if first is None or generation_round <= first:
                initial_records.append(record)
            if last is not None and generation_round > last:
                tail_records.append(record)
        usage[rid] = {
            "overall": _usage(own, raw),
            "through_first_gain_context_proxy": _usage(initial_records, raw),
            "final_no_gain_tail_context_proxy": _usage(tail_records, raw),
            "first_gain_round": first,
            "last_gain_round": last,
            "stop_reason": result["stop_reason"],
            "terminal_stagnation_context_proxy": _usage(
                tail_records if last is not None else own, raw
            )
            if result["stop_reason"] == "stagnation"
            else None,
            "stage_note": "Context-creation-round proxy, not exact candidate-round accounting. First-gain proxy includes requests through its candidate; no-gain-tail uses contexts created after final accepted candidate. No gain => allrequests in first-gain stage, tail not applicable. Ambiguous linkage excluded from stages, always included overall.",
        }
        sent = {
            q["active_context_index"]
            for q in requests.values()
            if q["run_id"] == rid and q["match_status"] == "exact_unique"
        }
        for index in sorted(sent):
            row = source_metrics(sources[module_id], state, index)
            row.update(
                run_id=rid,
                module_id=module_id,
                context_index=index,
                phase="initial"
                if index == 0
                else "after_rotation"
                if state["contexts"][index].get("reason") == "criterion_rotation"
                else "after_gain",
                active_request_count=sum(
                    q["run_id"] == rid
                    and q["match_status"] == "exact_unique"
                    and q["active_context_index"] == index
                    for q in requests.values()
                ),
            )
            context_rows.append(row)
    rows = []
    for pair in pairs:
        a, b = [results[pair[arm + "_run_id"]] for arm in ARMS]
        ac, bc = [dict(r["config"]) for r in (a, b)]
        require(
            ac.pop("source_presentation", "reconstruct") == "reconstruct"
            and bc.pop("source_presentation", "reconstruct") == "prompt_only"
            and ac == bc,
            "Arms differ beyond source_presentation",
        )
        require(
            ac["repeat"] == pair["repeat"]
            and ac["project_root"] + "::" + ac["target_file"] == pair["module_id"],
            "Pair identity mismatch",
        )
        require(
            a["fingerprints"]["project"] == b["fingerprints"]["project"]
            and a["fingerprints"]["environment"] == b["fingerprints"]["environment"]
            and a["fingerprints"]["generator"] == b["fingerprints"]["generator"],
            "Pair source/environment/runtime differs",
        )
        row = dict(pair)
        for metric in ("line", "branch"):
            den = sum((t["end"] is None) == (metric == "line") for t in a["coverage"]["universe"])
            vals = []
            for result in (a, b):
                vals.append(
                    Fraction(
                        sum(
                            (t["end"] is None) == (metric == "line")
                            for t in result["coverage"]["covered"]
                        ),
                        den,
                    )
                    if den and classifications[result["run_id"]].startswith("valid")
                    else None
                )
            delta = vals[0] - vals[1] if vals[0] is not None and vals[1] is not None else None
            row[metric] = {
                "reconstruct": float(vals[0]) if vals[0] is not None else None,
                "prompt_only": float(vals[1]) if vals[1] is not None else None,
                "difference_fraction": [delta.numerator, delta.denominator]
                if delta is not None
                else None,
                "denominator": den,
                "status": "structural_na"
                if not den
                else "observed"
                if delta is not None
                else "invalid_na",
            }
        ai, bi = [usage[pair[arm + "_run_id"]]["overall"]["input_token_interval"] for arm in ARMS]
        row["input_difference_interval"] = [ai[0] - bi[1], ai[1] - bi[0]]
        rows.append(row)
    summary = {}
    for metric in ("line", "branch"):
        module_values = []
        missing = []
        na = []
        for mid in sorted(modules):
            members = [r[metric] for r in rows if r["module_id"] == mid]
            if all(r["status"] == "structural_na" for r in members):
                na.append(mid)
                continue
            if any(r["difference_fraction"] is None for r in members):
                missing.append(mid)
                continue
            module_values.append(
                sum((Fraction(*r["difference_fraction"]) for r in members), Fraction())
                / len(repeats)
            )
        value = (
            sum(module_values, Fraction()) / len(module_values)
            if module_values and not missing
            else None
        )
        summary[metric] = {
            "difference_pp": float(value * 100) if value is not None else None,
            "invalid_module_ids": missing,
            "structural_na_module_ids": na,
        }
    totals = {
        arm: {
            name: sum(usage[p[arm + "_run_id"]]["overall"][name] for p in pairs)
            for name in (
                "calls",
                "known_input_tokens",
                "unknown_input_bound",
                "unknown_output_bound",
                "known_output_tokens",
                "known_usd",
                "unknown_reserved_usd",
            )
        }
        for arm in ARMS
    }
    for total in totals.values():
        known_total = total["known_input_tokens"] + total["known_output_tokens"]
        total["total_token_interval"] = [
            known_total,
            known_total + total["unknown_input_bound"] + total["unknown_output_bound"],
        ]
        total["cost_interval_usd"] = [
            total["known_usd"],
            total["known_usd"] + total["unknown_reserved_usd"],
        ]
        total["input_token_interval"] = [
            total["known_input_tokens"],
            total["known_input_tokens"] + total["unknown_input_bound"],
        ]
    problem = []
    for arm in ARMS:
        for mid in sorted(modules):
            for phase in ("initial", "postgain"):
                members = [
                    r
                    for r in context_rows
                    if r["source_presentation"] == arm
                    and r["module_id"] == mid
                    and (r["phase"] == "initial") == (phase == "initial")
                ]
                record = {"arm": arm, "module_id": mid, "phase": phase, "contexts": len(members)}
                for dimension in (
                    "full_module",
                    "focused_callable",
                    "full_module_with_shared_support",
                    "focused_callable_with_shared_support",
                ):
                    before = sum(r[dimension]["original"]["alternatives"] for r in members)
                    after = sum(r[dimension]["source_and_anchors"]["alternatives"] for r in members)
                    record[dimension] = {
                        "before": before,
                        "after": after,
                        "reduction": (before - after) / before if before else None,
                    }
                problem.append(record)
    return {
        "schema_version": 1,
        "analysis": "source_presentation_ablation",
        "source_problem_summaries": problem,
        "pairs": rows,
        "coverage": summary,
        "usage_by_run": usage,
        "usage_totals": totals,
        "sent_source_metrics": context_rows,
        "issues": issues,
        "interpretation": "Reconstruct minus prompt_only; fixed sample descriptive contrast. No automatic acceptance or significance claim. Current independent histories/states may differ; this is a complete-trajectory intervention.",
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("design", "protocol", "results", "ledger", "audit", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    require(not args.output.exists(), "Output exists")

    def read(path: Path) -> Any:
        return json.loads(path.read_text())

    design, ledger, audit = map(read, (args.design, args.ledger, args.audit))
    protocol = read(args.protocol)
    require(
        protocol["design"]["sha256"] == file_hash(args.design)
        and Path(protocol["design"]["path"]).resolve() == args.design.resolve(),
        "Protocol/design hash mismatch",
    )
    from adaptive_testgen.generation.engine import RunConfig, config_dict

    plans = {
        stable_hash(config_dict(RunConfig(**c)))[:24]: config_dict(RunConfig(**c))
        for c in protocol["runs"]
    }
    require(
        len(plans) == len(protocol["runs"]) == 2 * len(design["pairs"])
        and set(plans) == {pair[arm + "_run_id"] for pair in design["pairs"] for arm in ARMS},
        "Protocol run matrix differs from exact design",
    )
    require(audit["ledger_sha256"] == file_hash(args.ledger), "Audit ledger differs")
    results: dict[str, Any] = {}
    checkpoints: dict[str, Any] = {}
    raw = {}
    sources = {}
    hashes = {}
    for path in (
        args.design,
        args.protocol,
        args.ledger,
        args.audit,
        Path(__file__),
        Path(__file__).with_name("compare-native-coverup.py"),
    ):
        hashes[str(path.resolve())] = file_hash(path)
    for pair in design["pairs"]:
        for arm in ARMS:
            rid = pair[arm + "_run_id"]
            for filename, target in (("result.json", results), ("checkpoint.json", checkpoints)):
                path = args.results / rid / filename
                target[rid] = read(path)
                hashes[str(path.resolve())] = file_hash(path)
    for module in design["modules"]:
        path = Path(module["project_root"]) / module["target_file"]
        sources[module["module_id"]] = path.read_bytes().decode()
        hashes[str(path.resolve())] = file_hash(path)
    for row in audit["requests"]:
        path = Path(row["request_path"])
        require(file_hash(path) == row["request_sha256"], "Changed request audit")
        require(
            row["request_id"] not in raw and path.name == row["request_id"] + ".json",
            "Duplicate/misnamed request",
        )
        raw[row["request_id"]] = read(path)
        hashes[str(path.resolve())] = file_hash(path)
    from adaptive_testgen.generation.engine import project_hashes
    from adaptive_testgen.runtime.formal import environment_fingerprint

    environments = {}
    for module in design["modules"]:
        require(
            project_hashes(Path(module["project_root"])) == module["source_inventory"],
            "Original project changed",
        )
        python = module["canonical_python"]
        if python not in environments:
            environments[python] = environment_fingerprint(python)
        require(
            environments[python] == module["canonical_environment_fingerprint"],
            "Original environment changed",
        )
    for result in results.values():
        require(result["config"] == plans[result["run_id"]], "Result differs from protocol config")
        generator = result["fingerprints"]["generator"]
        require(generator == protocol["runtime"], "Result differs from single protocol runtime")
        require(
            generator["dirty"] is False
            and len(generator["commit"]) == 40
            and generator["source_files"],
            "Missing clean generator provenance",
        )
    result = evaluate(design, results, checkpoints, ledger, audit, raw, sources)
    for path, expected in hashes.items():
        require(file_hash(Path(path)) == expected, "Changed analysis input")
    result["provenance"] = hashes
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
