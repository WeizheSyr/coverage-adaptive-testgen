#!/usr/bin/env python
"""Explicit no-API canonical-source-v2 migration of completed generation runs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from adaptive_testgen.evaluation.remeasure import remeasure_completed
from adaptive_testgen.generation.engine import code_provenance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkpoints', nargs='+', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--allow-canonical-source-v2', required=True, action='store_true')
    args = parser.parse_args()
    provenance = code_provenance()
    for checkpoint in args.checkpoints:
        result = remeasure_completed(checkpoint, args.output,
                                     expected_evaluation_provenance=provenance)
        print(json.dumps({'run_id': result['run_id'], 'valid': result['valid'],
                          'verified_admissions': len(result['replayed_accepted_trajectory'])}))


if __name__ == '__main__':
    main()
