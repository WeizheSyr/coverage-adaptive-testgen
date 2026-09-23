#!/usr/bin/env python
"""Hash preserved release evidence without exporting credentials or large model weights."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = [
    "artifacts/pilot-v1",
    "artifacts/pilot-extensions-v1",
    "artifacts/primary-finalized-v1",
    "artifacts/extensions-finalized-v2",
    "artifacts/reports/primary-v2",
    "artifacts/reports/extensions-v2",
    "artifacts/history-pilot-v1",
    "artifacts/coverup-project-pilot-v1",
    "artifacts/coverup-project-pilot-v2",
    "artifacts/pynguin-project-pilot-v1",
    "artifacts/api-calls",
    "env-locks",
    "benchmarks/env-locks",
    "benchmarks/manifests",
]
FILES = [
    "artifacts/api-budget.json",
    "artifacts/final-clean-rebuild.log",
    "artifacts/final-integrated-v2.log",
    "artifacts/primary-finalization-v1.log",
    "artifacts/extensions-finalization-v2.log",
    "artifacts/obsidian-lint.json",
    "artifacts/benchmarks/cm-py-full-v4.json",
    "artifacts/benchmarks/cm-py-environment-verified-v1.json",
    "artifacts/benchmarks/formal-proposed-v2.json",
    "artifacts/compressor/model-manifest.json",
    "artifacts/compressor/reconstruction-validation.json",
    "artifacts/compressor/proof-v1.json",
    "artifacts/compressor/proof-rebuild-v1.json",
    "artifacts/baselines/coverup-historical/source-receipt.json",
    "artifacts/baselines/coverup-historical/rebuild-proof.json",
]


def main() -> None:
    paths = {ROOT / name for name in FILES}
    for name in DIRECTORIES:
        paths.update(p for p in (ROOT / name).rglob("*") if p.is_file())
    missing = [str(p.relative_to(ROOT)) for p in paths if not p.is_file()]
    if missing:
        raise ValueError(f"Missing evidence: {missing}")
    ledger = json.loads((ROOT / "artifacts/api-budget.json").read_text())
    requests = list(ledger["requests"].values())
    result = {
        "schema_version": 1,
        "date": "2026-09-23",
        "scope": "M0-M6 implementation and pilots; formal benchmark not run",
        "runtime_freeze": "a506148",
        "generation_freeze": "c5a4dba",
        "primary_evaluation_freeze": "347ae9d",
        "extension_evaluation_freeze": "a506148",
        "validation": {
            "final_tests_passed": 159,
            "ruff": "passed",
            "mypy": "passed",
            "independent_core_environment": "adaptive-testgen-final",
            "benchmark_projects_rebuilt": 24,
            "module_import_and_universe_matches": 509,
            "primary_runs_remeasured": 72,
            "extension_runs_remeasured": 16,
            "history_arms": 3,
            "hosted_ci": "not independently observed",
        },
        "campaign": {
            "authorized_usd": ledger["limits"]["usd"],
            "known_usage_cost_usd": sum(r.get("actual_usd", 0) for r in requests),
            "retained_reservations_usd": sum(
                r["reserved_usd"] for r in requests if r["status"] in ("pending", "unknown")
            ),
            "calls": len(requests),
            "unknown_calls": sum(r["status"] == "unknown" for r in requests),
            "pending_calls": sum(r["status"] == "pending" for r in requests),
            "scope": "All implementation and pilot tracks in the canonical ledger; excludes pre-authorization model availability probe; usage-priced estimate, not invoice",
        },
        "formal": {"status": "draft_not_run", "runs": 12216, "sum_run_ceilings_usd": 244.32},
        "files": [
            {
                "path": str(p.relative_to(ROOT)),
                "bytes": p.stat().st_size,
                "sha256": sha256(p.read_bytes()).hexdigest(),
            }
            for p in sorted(paths)
        ],
    }
    destination = ROOT / "docs/release-evidence.json"
    if destination.exists():
        raise FileExistsError(
            "Release inventories are immutable; archive/name a new revision explicitly"
        )
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"files": len(paths), "campaign": result["campaign"]}, indent=2))


if __name__ == "__main__":
    main()
