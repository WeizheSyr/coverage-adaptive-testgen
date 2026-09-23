#!/usr/bin/env python
"""Canonical offline replay of saved native CoverUp tests; never calls a model."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from adaptive_testgen.evaluation.coverup_replay import inspect_native, replay_coverup


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifact', type=Path)
    parser.add_argument('--inspect-only', action='store_true')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--python')
    parser.add_argument('--expected-environment')
    parser.add_argument('--prefix-manifest', type=Path)
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--stability-repeats', type=int, default=2)
    args = parser.parse_args()
    if args.inspect_only:
        inspected = inspect_native(args.artifact)
        print(json.dumps({'run_id': inspected['native']['run_id'], 'files': list(inspected['suite']),
                          'target': inspected['target'], 'original_artifacts_verified': len(inspected['artifacts'])}))
        return
    if not args.output or not args.python or not args.expected_environment:
        parser.error('--output, --python and --expected-environment required for replay')
    result = replay_coverup(args.artifact, args.output, python=args.python,
                           expected_environment=args.expected_environment,
                           prefix_manifest=args.prefix_manifest, timeout=args.timeout,
                           stability_repeats=args.stability_repeats)
    print(json.dumps({'run_id': result['run_id'], 'valid': result['valid'],
                      'native_accepted_test_files': result['native_accepted_test_files']}))


if __name__ == '__main__':
    main()
