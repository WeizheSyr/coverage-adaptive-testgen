#!/usr/bin/env python
"""Inspect saved sent inputs without issuing model requests."""
import argparse
import json
from pathlib import Path

from adaptive_testgen.evaluation.context_audit import audit_sent_contexts, write_audit

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--runs', type=Path, nargs='+', default=[Path('artifacts/pilot-v1'), Path('artifacts/pilot-extensions-v1')])
parser.add_argument('--audit-dir', type=Path, default=Path('artifacts/api-calls'))
parser.add_argument('--ledger', type=Path, default=Path('artifacts/api-budget.json'))
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
report = audit_sent_contexts(args.runs, args.audit_dir, args.ledger)
write_audit(report, args.output)
print(json.dumps(report['summary'], indent=2))
