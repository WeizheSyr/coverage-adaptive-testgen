#!/usr/bin/env python
"""Derive offline results from immutable completed/rejected generation checkpoints."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from adaptive_testgen.evaluation.finalize import finalize_checkpoint
from adaptive_testgen.generation.engine import code_provenance
from adaptive_testgen.runtime.storage import atomic_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path, help="Checkpoint files or roots containing */checkpoint.json")
    parser.add_argument("--audit-dir", action="append", default=[], type=Path)
    parser.add_argument("--output", required=True, type=Path, help="NEW derived-output root")
    args = parser.parse_args()
    checkpoints = []
    for source in args.sources:
        checkpoints.extend([source] if source.is_file() else sorted(source.glob("*/checkpoint.json")))
    if not checkpoints or len(set(p.resolve() for p in checkpoints)) != len(checkpoints):
        raise ValueError("No checkpoints or duplicate checkpoint inputs")
    args.output.mkdir(parents=True, exist_ok=False)
    evaluator = code_provenance()
    atomic_json(args.output / "evaluation-manifest.json", {"evaluation_provenance": evaluator,
                                                          "api_calls": 0, "checkpoint_count": len(checkpoints)})
    status = []
    for checkpoint in checkpoints:
        try:
            result = finalize_checkpoint(checkpoint, args.output, audit_dirs=args.audit_dir,
                                         expected_evaluation_provenance=evaluator)
            row = {"checkpoint": str(checkpoint.resolve()), "run_id": result["run_id"],
                   "status": "finalized", "valid": result["valid"], "stop_reason": result["stop_reason"]}
        except Exception as error:
            row = {"checkpoint": str(checkpoint.resolve()), "status": "failed",
                   "error_type": type(error).__name__, "error": str(error)}
        status.append(row)
        atomic_json(args.output / "finalization-status.json", status)
        print(json.dumps(row), flush=True)
    if any(row["status"] != "finalized" for row in status):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
