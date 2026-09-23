#!/usr/bin/env python3
"""Validate or serially dispatch a technically finalized formal manifest."""
import argparse
import asyncio
import json
from pathlib import Path

from adaptive_testgen.runtime.formal import dispatch, read, validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--campaign', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--validate', action='store_true')
    mode.add_argument('--live', action='store_true')
    args = parser.parse_args()
    manifest = read(args.manifest)
    if args.validate:
        print(json.dumps(validate(manifest, args.campaign), indent=2))
    elif args.output is None:
        parser.error('--live requires --output')
    else:
        print(json.dumps(asyncio.run(dispatch(manifest, args.campaign, args.output)), indent=2))


if __name__ == '__main__':
    main()
