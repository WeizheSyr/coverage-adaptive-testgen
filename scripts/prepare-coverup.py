#!/usr/bin/env python
"""Prepare immutable historical CoverUp archive and install a wheel from a disposable copy."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

COMMIT = '130238ebedff38c7671a4a7d47fbea942f13b527'
ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream-git', type=Path, default=ROOT.parent / 'coverup')
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/baselines/coverup-historical')
    parser.add_argument('--install', action='store_true', help='Install into this explicit Conda interpreter')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    archive = args.output / f'coverup-{COMMIT}.tar'
    content = subprocess.check_output(['git', '-C', str(args.upstream_git), 'archive', '--format=tar', COMMIT])
    if archive.exists() and archive.read_bytes() != content:
        raise ValueError('Existing archive differs; preserve it and choose another output')
    if not archive.exists():
        archive.write_bytes(content)
    receipt = {'repository': 'https://github.com/plasma-umass/coverup', 'commit': COMMIT,
               'archive_sha256': hashlib.sha256(content).hexdigest(), 'files': {}}
    with tarfile.open(archive) as tar:
        for member in tar.getmembers():
            if member.isfile():
                stream = tar.extractfile(member)
                assert stream is not None
                receipt['files'][member.name] = hashlib.sha256(stream.read()).hexdigest()
    (args.output / 'source-receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
    if args.install:
        wheels = args.output / 'wheels'
        wheels.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='coverup-wheel-') as temporary:
            with tarfile.open(archive) as tar:
                tar.extractall(temporary, filter='data')
            subprocess.run([sys.executable, '-m', 'pip', 'wheel', '--no-deps', '--no-build-isolation',
                            '--wheel-dir', str(wheels), temporary], check=True)
        files = sorted(wheels.glob('*.whl'))
        if len(files) != 1:
            raise ValueError('Expected exactly one upstream wheel')
        subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-deps', str(files[0])], check=True)
        print(json.dumps({'archive': str(archive), 'installed_wheel': str(files[0]),
                          'wheel_sha256': hashlib.sha256(files[0].read_bytes()).hexdigest()}))
    else:
        print(json.dumps({'archive': str(archive), 'sha256': receipt['archive_sha256']}))


if __name__ == '__main__':
    main()
