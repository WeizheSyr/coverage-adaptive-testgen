#!/usr/bin/env python3
"""Raw-backed branch mechanism gate for an explicitly fixed adaptive-only design."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path
from typing import Any

SPEC = importlib.util.spec_from_file_location(
    "original_branch_gate", Path(__file__).with_name("evaluate-branch-elimination-gates.py")
)
assert SPEC and SPEC.loader
OLD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OLD)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_api_binding(path: Path, raw: dict[str, Any], records: dict[str, Any]) -> None:
    request_id = raw.get("request_id")
    require(path.name == str(request_id) + ".json", "API filename/request identity mismatch")
    require(
        request_id in records and raw.get("run_id") == records[request_id]["run_id"],
        "Raw API/ledger run identity mismatch",
    )


def evaluate(
    design: dict[str, Any],
    planned: list[dict[str, Any]],
    decomposition: dict[str, Any],
    results: dict[str, Any],
    request_counts: dict[str, int],
) -> dict[str, Any]:
    from adaptive_testgen.evaluation.paired_bounds import universe_hash

    modules = {m["module_id"]: m for m in design["modules"]}
    repeats = design["repeat_ids"]
    require(
        design["schema_version"] == 1
        and design["scope"] in ("development", "validation", "formal"),
        "Unknown design",
    )
    require(
        bool(modules)
        and len(modules) == len(design["modules"])
        and bool(repeats)
        and len(set(repeats)) == len(repeats)
        and all(type(x) is int for x in repeats),
        "Invalid fixed design",
    )
    plans = {OLD.digest(c)[:24]: c for c in planned}
    pairs = {p["adaptive_run_id"]: p for p in design["pairs"]}
    require(
        len(plans)
        == len(planned)
        == len(pairs)
        == len(design["pairs"])
        == len(modules) * len(repeats)
        and set(plans) == set(pairs) == set(results) == set(request_counts),
        "Incomplete adaptive matrix",
    )
    require(
        {(p["module_id"], p["repeat"]) for p in pairs.values()}
        == {(m, r) for m in modules for r in repeats},
        "Missing/duplicate fixed module-repeat",
    )
    denominators = {}
    for rid, config in plans.items():
        pair, result = pairs[rid], results[rid]
        require(
            config["strategy"] == "adaptive"
            and config.get("qualname") is None
            and OLD.key(config) == pair["module_id"]
            and config["repeat"] == pair["repeat"],
            "Wrong adaptive configuration",
        )
        module = modules[pair["module_id"]]
        require(
            OLD.key(config) == module["project_root"] + "::" + module["target_file"],
            "Design module identity mismatch",
        )
        require(result["run_id"] == rid and result["config"] == config, "Result/config mismatch")
        initial = result["initial_coverage"]
        require(
            universe_hash(initial)
            == module["universe_sha256"]
            == universe_hash(result["coverage"]),
            "Preflight original universe mismatch",
        )
        denominators[pair["module_id"]] = sum(t["end"] is not None for t in initial["universe"])
        OLD.integer(request_counts[rid])
    require(decomposition["mode"] == "actual", "Actual sent decomposition required")
    issues = [
        {"kind": "unresolved_attribution", "record": x}
        for x in decomposition.get("skipped", [])
        if x.get("reason") != "constructed_not_sent"
    ]
    contexts = {}
    for row in decomposition["contexts"]:
        rid = row["run_id"]
        require(rid in plans, "Unexpected context run")
        c = plans[rid]
        require(
            row["mode"] == "actual"
            and row["strategy"] == row["original_strategy"] == "adaptive"
            and row["module_id"] == OLD.key(c)
            and row["module"] == c["target_file"]
            and row["phase"] in OLD.PHASES,
            "Stale context identity",
        )
        ident = (rid, row["context_index"])
        require(ident not in contexts, "Duplicate sent context")
        contexts[ident] = row
        OLD.validate_branch(row["branch_size"])
        for field in (
            "active_request_count",
            "history_occurrence_count",
            "excluded_ambiguous_active_request_count",
            "excluded_ambiguous_history_occurrence_count",
        ):
            OLD.integer(row[field])
        if (
            row["branch_size"]["ambiguities"]
            or row["excluded_ambiguous_active_request_count"]
            or row["excluded_ambiguous_history_occurrence_count"]
        ):
            issues.append({"kind": "ambiguous_mapping", "run_id": rid, "context_index": ident[1]})
        retention = row["branch_size"]["requested_retention"]
        if retention["total"] != retention["retained_count"]:
            issues.append(
                {"kind": "requested_branch_lost", "run_id": rid, "context_index": ident[1]}
            )
        if row["qualname"] is None:
            require(
                row["branch_size"]["original"]["alternatives"] == denominators[OLD.key(c)],
                "Context original universe differs from preflight",
            )
    per_context: Counter = Counter()
    per_run: Counter = Counter()
    ids = set()
    for request in decomposition["requests"]:
        ident = (request["run_id"], request["context_index"])
        require(
            request["request_id"] not in ids and ident in contexts, "Duplicate/unlinked request"
        )
        require(
            all(
                request[k] == contexts[ident][k]
                for k in ("mode", "strategy", "original_strategy", "module_id", "phase")
            ),
            "Request/context mismatch",
        )
        ids.add(request["request_id"])
        per_context[ident] += 1
        per_run[ident[0]] += 1
    require(
        all(
            per_context[k] == r["active_request_count"] and r["active_request_count"] > 0
            for k, r in contexts.items()
        ),
        "Sent context request counts differ",
    )
    if any(per_run[rid] != count for rid, count in request_counts.items()):
        issues.append({"kind": "missing_or_ambiguous_requests"})
    rows = list(contexts.values())
    module_rows, fractions = [], []
    for module_id in sorted(modules):
        chosen = [r for r in rows if r["module_id"] == module_id]
        post = [r for r in chosen if r["phase"] != "initial"]
        counts = OLD.counts(post)
        den = denominators[module_id]
        require(
            den > 0 or counts["before_alternatives"] == 0, "Structural NA contains branch exposure"
        )
        fraction = (
            Fraction(counts["deleted_alternatives"], counts["before_alternatives"])
            if den and counts["before_alternatives"]
            else Fraction()
        )
        fractions.append(fraction)
        module_rows.append(
            {
                "module_id": module_id,
                "original_module_branch_alternatives": den,
                "decision_contribution": float(fraction),
                "decision_contribution_fraction": [fraction.numerator, fraction.denominator],
                "status": "structural_na"
                if not den
                else "no_postgain_opportunity"
                if not counts["before_alternatives"]
                else "observed",
                "postgain_context_instance": counts,
                "postgain_request_weighted_secondary": OLD.counts(post, "active_request_count"),
                "phases": {
                    p: OLD.counts([r for r in chosen if r["phase"] == p]) for p in OLD.PHASES
                },
            }
        )
    macro = sum(fractions, Fraction()) / len(modules)
    retained = [r["branch_size"]["requested_retention"] for r in rows]
    passed = macro >= Fraction(1, 10)
    return {
        "schema_version": "adaptive-branch-gates-v1",
        "planned_runs": len(plans),
        "fixed_module_denominator": len(modules),
        "threshold": 0.1,
        "macro_original_alternative_reduction": float(macro),
        "macro_fraction": [macro.numerator, macro.denominator],
        "branch_gate": "pass" if passed else "fail",
        "attribution_gate": "fail" if issues else "pass",
        "decision": "pass" if passed and not issues else "fail",
        "issues": issues,
        "modules": module_rows,
        "retention": {
            "contexts": len(rows),
            "requested": sum(r["total"] for r in retained),
            "retained": sum(r["retained_count"] for r in retained),
        },
        "phases": {p: OLD.counts([r for r in rows if r["phase"] == p]) for p in OLD.PHASES},
        "pooled_postgain_secondary": OLD.counts([r for r in rows if r["phase"] != "initial"]),
        "weighting": "Fixed design module macro of own actually sent postgain+rotation context-instance count ratios; source+anchors; no-opportunity and structural zero contribute0. Coverage comparison is separate.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("design", "protocol", "decomposition", "results", "ledger", "audit-dir", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "Output already exists")

    def read(p: Path | str) -> Any:
        return json.loads(Path(p).read_text())

    design, protocol, decomposition, ledger = map(
        read, (args.design, args.protocol, args.decomposition, args.ledger)
    )
    require(
        protocol["design"]["sha256"] == OLD.file_hash(args.design)
        and Path(protocol["design"]["path"]).resolve() == args.design.resolve(),
        "Protocol/design binding mismatch",
    )
    plan = protocol["evaluation_plan"]
    require(
        plan["branch_threshold"] == 0.1 and plan["requested_branch_retention"] == 1.0,
        "Wrong prospective branch threshold",
    )
    from adaptive_testgen.generation.engine import RunConfig, config_dict, project_hashes
    from adaptive_testgen.runtime.formal import environment_fingerprint

    planned = [config_dict(RunConfig(**c)) for c in protocol["runs"]]
    plans = {OLD.digest(c)[:24]: c for c in planned}
    OLD.verify_hashes(decomposition["input_hashes"])
    hashes = {
        str(p.resolve()): OLD.file_hash(p)
        for p in (
            args.design,
            args.protocol,
            args.decomposition,
            args.ledger,
            Path(__file__),
            Path(str(OLD.__file__)),
        )
    }
    hashes.update(decomposition["input_hashes"])
    results, states, audits = {}, {}, []
    environments, projects = {}, {}
    for rid, c in plans.items():
        path = args.results / rid / "result.json"
        result = read(path)
        require(result["run_id"] == rid and result["config"] == c, "Result identity mismatch")
        fp = result["fingerprints"]
        gen = fp["generator"]
        require(
            not gen["dirty"] and gen["commit"] == protocol["runtime_commit"],
            "Wrong result generator",
        )
        if "runtime" in protocol:
            require(gen == protocol["runtime"], "Generator source files changed")
        if c["python"] not in environments:
            environments[c["python"]] = environment_fingerprint(c["python"])
        if c["project_root"] not in projects:
            projects[c["project_root"]] = project_hashes(Path(c["project_root"]))
        require(
            fp["environment"] == environments[c["python"]]
            and fp["project"] == projects[c["project_root"]],
            "Result source/environment changed",
        )
        results[rid] = result
        hashes[str(path.resolve())] = OLD.file_hash(path)
    for path in decomposition["input_hashes"]:
        if Path(path).suffix != ".json":
            continue
        value = read(path)
        if (
            isinstance(value, dict)
            and {"ledger_path", "runs", "contexts", "requests"} <= value.keys()
        ):
            require(
                value["ledger_sha256"] == OLD.file_hash(args.ledger),
                "Sent audit uses different ledger snapshot",
            )
            audits.append(value)
        if (
            isinstance(value, dict)
            and isinstance(value.get("state"), dict)
            and "config" in value["state"]
        ):
            state = value["state"]
            rid = state["run_id"]
            require(
                value.get("sha256") == OLD.digest(state) and rid in plans and rid not in states,
                "Bad/duplicate checkpoint",
            )
            require(
                state["config"] == plans[rid]
                and state.get("result") == results[rid]
                and state["fingerprints"] == results[rid]["fingerprints"],
                "Incomplete/mismatched checkpoint",
            )
            states[rid] = state
    require(set(states) == set(plans), "Missing checkpoint inventory")
    selected = {k: v for k, v in ledger["requests"].items() if v["run_id"] in plans}
    raw = {}
    for path in args.audit_dir.glob("*.json"):
        value = read(path)
        if value.get("run_id") not in plans:
            continue
        validate_api_binding(path, value, selected)
        rid = value["request_id"]
        require(rid not in raw, "Duplicate API audit")
        raw[rid] = value
        hashes[str(path.resolve())] = OLD.file_hash(path)
    require(set(raw) == set(selected), "Ledger/raw API request inventory mismatch")
    seen = set()
    for audit in audits:
        for row in audit["requests"]:
            rid = row["request_id"]
            require(
                rid in selected and rid not in seen and row["run_id"] == selected[rid]["run_id"],
                "Sent request/ledger mismatch",
            )
            raw_path = (args.audit_dir / (rid + ".json")).resolve()
            require(
                row["request_sha256"] == OLD.file_hash(raw_path)
                and row["payload_sha256"]
                == hashlib.sha256(
                    json.dumps(raw[rid]["request"], sort_keys=True).encode()
                ).hexdigest(),
                "Sent audit payload differs from original API request",
            )
            seen.add(rid)
    require(seen == set(selected), "Sent audit omitted ledger requests")
    OLD.verify_audit_links(decomposition, audits)
    OLD.verify_context_metrics(decomposition, states)
    counts = {rid: sum(v["run_id"] == rid for v in selected.values()) for rid in plans}
    out = evaluate(design, planned, decomposition, results, counts)
    out.update(
        provenance=hashes,
        decomposition_runtime=decomposition["runtime"],
        evidence_hashes_verified=True,
    )
    OLD.verify_hashes(hashes)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(out, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
