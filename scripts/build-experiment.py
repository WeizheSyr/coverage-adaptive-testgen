"""Build a verified CM+PY RunConfig matrix without executing or spending anything."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import Any

from adaptive_testgen.generation.engine import RunConfig
from adaptive_testgen.schema import stable_hash

ROOT = Path(__file__).resolve().parents[1]


def _decimal(value: Any) -> Decimal:
    number = Decimal(str(value))
    if not number.is_finite() or number <= 0:
        raise ValueError("Budgets must be finite and positive")
    return number


def campaign_headroom(campaign_path: Path) -> dict[str, Any]:
    """Read atomic JSON snapshots only: never open/create/configure a ledger."""
    campaign_path = campaign_path.resolve(strict=True)
    campaign = json.loads(campaign_path.read_text())
    ledger_path = (campaign_path.parent / campaign["ledger"]).resolve()
    configured = Decimal(str(campaign["max_usd"]))
    result: dict[str, Any] = {"campaign_path": str(campaign_path), "campaign_id": campaign["campaign_id"],
                              "authorization_scope": campaign["authorization"],
                              "configured_max_usd": float(configured), "ledger_path": str(ledger_path),
                              "observed_at_utc": datetime.now(UTC).isoformat(),
                              "ledger_created_or_modified": False}
    if not ledger_path.exists():
        result.update(ledger_exists=False, available_usd=None,
                      status="ledger_not_created; available headroom is not independently evidenced")
        return result
    raw = ledger_path.read_bytes()
    ledger = json.loads(raw)
    limit = Decimal(str(ledger["limits"]["usd"]))
    if limit != configured:
        raise ValueError("Existing ledger ceiling differs from campaign; refusing to reinterpret authority")
    actual = sum((Decimal(str(row.get("actual_usd", 0))) for row in ledger["requests"].values()), Decimal(0))
    reserved = sum((Decimal(str(row["reserved_usd"])) for row in ledger["requests"].values()
                    if row["status"] in {"pending", "unknown"}), Decimal(0))
    result.update(ledger_exists=True, ledger_sha256=sha256(raw).hexdigest(), actual_usd=float(actual),
                  pending_unknown_reserved_usd=float(reserved), available_usd=float(max(Decimal(0), limit - actual - reserved)),
                  status="read_only_snapshot; live headroom can change", prices=ledger.get("prices"))
    return result


def build_matrix(manifest: dict[str, Any], protocol: dict[str, Any], *, source_directory: Path,
                 conda_envs: Path, budgets: list[Any] | None = None, repeats: int | None = None,
                 projects: list[str] | None = None, modules: list[str] | None = None,
                 verify_files: bool = True) -> dict[str, Any]:
    if not manifest.get("environment_validation", {}).get("all_passed"):
        raise ValueError("Source/environment manifest has not passed the full verification gate")
    budgets_decimal = [_decimal(b) for b in (budgets if budgets is not None else protocol["independent_usd_budgets"])]
    if not budgets_decimal or len(set(budgets_decimal)) != len(budgets_decimal):
        raise ValueError("Budgets must be nonempty and unique")
    repeat_count = repeats if repeats is not None else protocol["independent_repeats"]
    if type(repeat_count) is not int or repeat_count < 1:
        raise ValueError("Independent repeat count must be a positive integer")
    selected = [target for target in manifest["targets"]
                if (projects is None or target["project"] in projects)
                and (modules is None or target["module"] in modules)]
    if not selected:
        raise ValueError("No targets match selection")
    if projects and set(projects) - {target["project"] for target in selected}:
        raise ValueError("Requested project has no selected target")
    if modules and set(modules) - {target["module"] for target in selected}:
        raise ValueError("Requested module has no selected target")
    variants = protocol["mechanism_variants"]
    if len({variant["name"] for variant in variants}) != len(variants):
        raise ValueError("Mechanism variant names are not unique")
    runs: list[dict[str, Any]] = []
    provenance = []
    target_metadata = []
    ids = set()
    for target in selected:
        validation = target["runtime_validation"]
        if not validation["passed"] or not validation["stable_target_universe"]:
            raise ValueError(f"Unverified target: {target['target_id']}")
        original_root = (source_directory / target["project"]).resolve()
        source_root = target.get("source_root", "")
        project_root = (original_root / source_root).resolve()
        original_file = (original_root / target["file"]).resolve()
        if not project_root.is_relative_to(original_root) or not original_file.is_relative_to(project_root):
            raise ValueError("Source mapping escapes pinned project")
        target_file = str(original_file.relative_to(project_root))
        methods = target.get("methods", [])
        if any(method.get("stratum") not in {"complex", "ordinary"} for method in methods):
            raise ValueError("Manifest contains unrecognized method complexity labels")
        module_stratum = "no_callable" if not methods else "complex" if any(method["stratum"] == "complex" for method in methods) else "ordinary"
        target_metadata.append({"project": str(project_root), "target_file": target_file,
                                "qualname": None, "target_id": target["target_id"],
                                "labels": {"complexity": module_stratum, "suite": target["suite"],
                                           "benchmark_project": target["project"]}})
        environment = validation["environment"]
        python = (conda_envs / environment / "bin/python").resolve()
        if verify_files:
            if sha256(original_file.read_bytes()).hexdigest() != target["source_sha256"]:
                raise ValueError(f"Current source changed: {target['target_id']}")
            if not python.is_file():
                raise ValueError(f"Missing verified Conda interpreter: {python}")
        for variant in variants:
            for repeat in range(repeat_count):
                for budget in budgets_decimal:
                    budget_text = format(budget.normalize(), "f")
                    values = {"project_root": str(project_root), "target_file": target_file,
                              "module_name": target["module"], "qualname": None,
                              "strategy": variant["strategy"], "history": variant["history"],
                              "dependencies": variant["dependencies"], "repeat": repeat,
                              "python": str(python), "backend": "bubblewrap", "model_identity": protocol["model_identity"],
                              "budget_label": f"formal-independent-usd-{budget_text}", "max_usd": float(budget),
                              "initial_tests": None, "history_seed": None,
                              **{name: protocol[name] for name in ["max_rounds", "max_calls", "max_tokens", "wall_seconds", "max_stagnation", "stability_repeats"]}}
                    config = RunConfig(**values)
                    if verify_files:
                        config.validate()
                    run_id = stable_hash(values)
                    if run_id in ids:
                        raise ValueError("Matrix contains duplicate RunConfig identity")
                    ids.add(run_id)
                    runs.append(values)
                    provenance.append({"config_sha256": run_id, "target_id": target["target_id"],
                                       "suite": target["suite"], "project": target["project"],
                                       "variant": variant["name"], "environment": environment, "module_stratum": module_stratum,
                                       "original_project_root": str(original_root), "original_target_file": target["file"],
                                       "source_root": source_root, "source_sha256": target["source_sha256"],
                                       "target_universe_sha256": validation.get("target_universe_sha256"),
                                       "environment_evidence": manifest["environments"][target["project"]]})
    ceiling = Decimal(len(selected) * len(variants) * repeat_count) * sum(budgets_decimal)
    return {"schema_version": 1, "protocol_id": protocol["protocol_id"], "dry_run_only": True,
            "requires_separate_authorization": True, "formal_run_started": False,
            "model_identity": protocol["model_identity"], "unit": "whole_original_module",
            "budget_mode": "independent_runs_at_each_budget",
            "selected_modules": len(selected), "variants": len(variants), "independent_repeats": repeat_count,
            "budgets_usd": [float(budget) for budget in budgets_decimal], "run_count": len(runs),
            "required_sum_run_usd_ceilings": float(ceiling),
            "initial_suite": "empty_for_every_independent_run; no generated-test or history reuse",
            "budget_warning": protocol["budget_warning"], "module_complexity_rule": protocol.get("module_complexity_rule"),
            "target_metadata": target_metadata, "runs": runs, "run_provenance": provenance}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=ROOT / "configs/formal-protocol.json")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--budgets", nargs="+")
    parser.add_argument("--repeats", type=int)
    parser.add_argument("--projects", nargs="+")
    parser.add_argument("--modules", nargs="+")
    parser.add_argument("--conda-envs", type=Path, default=Path(sys.prefix).parent)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; preserve prior matrix and select a new versioned filename")
    protocol = json.loads(args.protocol.read_text())
    inventory_path = ROOT / protocol["verified_inventory"]
    inventory = json.loads(inventory_path.read_text())
    manifest_path = ROOT / protocol["verified_manifest"]
    raw = manifest_path.read_bytes()
    if sha256(raw).hexdigest() != inventory["full_manifest_sha256"]:
        parser.error("Verified manifest checksum does not match tracked inventory")
    result = build_matrix(json.loads(raw), protocol, source_directory=ROOT / protocol["source_directory"],
                          conda_envs=args.conda_envs, budgets=args.budgets, repeats=args.repeats,
                          projects=args.projects, modules=args.modules)
    result["provenance"] = {"verified_manifest": str(manifest_path), "manifest_sha256": sha256(raw).hexdigest(),
                            "protocol": str(args.protocol.resolve()), "protocol_sha256": sha256(args.protocol.read_bytes()).hexdigest()}
    result["campaign_snapshot"] = campaign_headroom(ROOT / protocol["campaign"])
    available = result["campaign_snapshot"].get("available_usd")
    result["exceeds_current_headroom"] = None if available is None else result["required_sum_run_usd_ceilings"] > available
    result["launch_authorized"] = False
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ["selected_modules", "run_count", "required_sum_run_usd_ceilings", "dry_run_only", "launch_authorized", "exceeds_current_headroom"]}, indent=2))


if __name__ == "__main__":
    main()
