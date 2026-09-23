#!/usr/bin/env python3
"""External FIFO TPM scheduling adapter; frozen generation sources stay untouched."""
from __future__ import annotations

import argparse
import asyncio
import importlib
import inspect
import json
import re
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any


class FIFOLimiter:
    """Serialize weighted acquisition using asyncio.Lock's FIFO waiter ordering."""

    def __init__(self, limiter: Any):
        self._limiter = limiter
        self._lock = asyncio.Lock()

    @property
    def max_rate(self) -> float:
        return float(self._limiter.max_rate)

    async def acquire(self, amount: float = 1) -> None:
        async with self._lock:
            await self._limiter.acquire(amount)


def fair_model_class(original: type) -> type:
    class FairResponsesModel(original):
        def __init__(self, *args: Any, **kwargs: Any):
            super().__init__(*args, **kwargs)
            self.tpm = FIFOLimiter(self.tpm)
    return FairResponsesModel


def validate_runtime(runtime: Path, expected: str) -> Path:
    if not runtime.is_absolute() or not re.fullmatch(r'[0-9a-f]{40}', expected):
        raise ValueError('Require absolute runtime and full expected commit SHA')
    runtime = runtime.resolve(strict=True)

    def git(*args: str) -> str:
        return subprocess.check_output(['git', '-C', str(runtime), *args], text=True).strip()

    if Path(git('rev-parse', '--show-toplevel')).resolve() != runtime:
        raise ValueError('Runtime must be the independent worktree root')
    if git('rev-parse', 'HEAD') != expected or git('status', '--porcelain'):
        raise ValueError('Runtime commit mismatch or dirty worktree')
    if not (runtime / 'src/adaptive_testgen/cli.py').is_file():
        raise ValueError('Frozen CLI missing')
    return runtime


def launch(runtime: Path, expected: str, receipt: Path, cli_args: list[str]) -> None:
    runtime = validate_runtime(runtime, expected)
    if not cli_args or cli_args[0] != 'batch':
        raise ValueError('Only the existing batch CLI is supported')
    if any(name == 'adaptive_testgen' or name.startswith('adaptive_testgen.') for name in sys.modules):
        raise ValueError('Frozen package must be imported fresh in this process')
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(runtime / 'src'))
    cli = importlib.import_module('adaptive_testgen.cli')
    model_module = importlib.import_module('adaptive_testgen.generation.models')
    for module in (cli, model_module):
        if not Path(inspect.getfile(module)).resolve().is_relative_to(runtime / 'src'):
            raise ValueError('Imported module is outside the expected frozen runtime')
    original = model_module.OpenAIResponsesModel
    if cli.OpenAIResponsesModel is not original:
        raise ValueError('Unexpected frozen CLI model binding')
    launcher = Path(__file__).resolve()
    proof = {'schema_version': 1, 'scope': 'external scheduling adapter, separate from generator provenance',
             'policy': 'asyncio_lock_fifo_tpm_acquisition_v1', 'runtime': str(runtime),
             'runtime_commit': expected, 'runtime_clean': True, 'launcher': str(launcher),
             'launcher_sha256': sha256(launcher.read_bytes()).hexdigest(),
             'cli_args': cli_args, 'changes': ['TPM acquisition order only'],
             'unchanged': ['RPM', 'TPM capacity', 'payload', 'budget reservation', 'generation source']}
    receipt.parent.mkdir(parents=True, exist_ok=True)
    with receipt.open('x') as stream:
        json.dump(proof, stream, indent=2)
        stream.write('\n')
    cli.OpenAIResponsesModel = fair_model_class(original)
    sys.argv = ['adaptive-testgen', *cli_args]
    cli.main()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--expected-commit', required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('cli_args', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    rest = args.cli_args[1:] if args.cli_args[:1] == ['--'] else args.cli_args
    launch(args.runtime, args.expected_commit, args.receipt, rest)


if __name__ == '__main__':
    main()
