#!/usr/bin/env python
"""Pure run reporting; execute with the project Conda Python."""
from __future__ import annotations

import argparse

from adaptive_testgen.evaluation import build_report, write_report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', nargs='+', help='Paths to completed result.json files')
    parser.add_argument('--ledger', action='append', default=[])
    parser.add_argument('--audit-dir', action='append', default=[])
    parser.add_argument('--output', required=True)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--bootstrap-samples', type=int, default=2000)
    parser.add_argument('--plots', action='store_true', help='Requires matplotlib in selected Conda environment')
    args = parser.parse_args()
    report = build_report(args.results, ledger_paths=tuple(args.ledger), audit_dirs=tuple(args.audit_dir),
                          seed=args.seed, bootstrap_samples=args.bootstrap_samples)
    for path in write_report(report, args.output, plots=args.plots):
        print(path)


if __name__ == '__main__':
    main()
