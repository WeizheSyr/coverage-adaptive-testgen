#!/usr/bin/env python
"""Pure run reporting; execute with the project Conda Python."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from adaptive_testgen.evaluation import build_report, write_report
from adaptive_testgen.generation.engine import RunConfig
from adaptive_testgen.schema import stable_hash


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="+", help="Paths to completed result.json files")
    parser.add_argument("--ledger", action="append", default=[])
    parser.add_argument("--audit-dir", action="append", default=[])
    parser.add_argument("--output", required=True)
    parser.add_argument(
        "--expected-matrix",
        help="Reconcile every planned RunConfig, including tasks lacking results",
    )
    parser.add_argument("--batch-status", action="append", default=[])
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--bootstrap-samples", type=int, default=2000)
    parser.add_argument(
        "--plots", action="store_true", help="Requires matplotlib in selected Conda environment"
    )
    args = parser.parse_args()
    expected = None
    metadata = {}
    if args.expected_matrix:
        matrix = json.loads(Path(args.expected_matrix).read_text())
        expected = [stable_hash(asdict(RunConfig(**row)))[:24] for row in matrix["runs"]]
        metadata = {
            (row["project"], row["target_file"], row.get("qualname")): row["labels"]
            for row in matrix.get("target_metadata", [])
        }
    report = build_report(
        args.results,
        expected_run_ids=expected,
        target_metadata=metadata,
        batch_status_paths=tuple(args.batch_status),
        ledger_paths=tuple(args.ledger),
        audit_dirs=tuple(args.audit_dir),
        seed=args.seed,
        bootstrap_samples=args.bootstrap_samples,
    )
    for path in write_report(report, args.output, plots=args.plots):
        print(path)


if __name__ == "__main__":
    main()
