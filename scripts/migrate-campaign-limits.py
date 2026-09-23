#!/usr/bin/env python3
"""Version administrative call/token ceilings without resetting the shared budget.

Default is a read-only preview. Apply only between terminal batches; all known
batch locks and the transaction lock are held while preserving the original ledger.
"""
from __future__ import annotations

import argparse
import copy
import fcntl
import json
import os
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from typing import Any

from adaptive_testgen.runtime.budget import BudgetLedger
from adaptive_testgen.runtime.storage import atomic_json
from adaptive_testgen.schema import stable_hash


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def prepare(campaign: dict[str, Any], ledger: dict[str, Any], *,
            calls: int, tokens: int) -> tuple[dict[str, Any], dict[str, Any]]:
    require(campaign['model'] == 'gpt-6-luna' and 0 < campaign['max_usd'] <= 200,
            'Authorized model/USD ceiling required')
    limits = {'usd': campaign['max_usd'], 'calls': campaign['max_calls'],
              'tokens': campaign['max_tokens'], 'wall_seconds': campaign['wall_seconds']}
    require(ledger['limits'] == limits and ledger['signature'] == stable_hash(
        {'limits': limits, 'prices': ledger['prices']}), 'Existing ledger binding differs')
    require(type(calls) is int and type(tokens) is int and calls >= limits['calls']
            and tokens >= limits['tokens'] and (calls, tokens) != (limits['calls'], limits['tokens']),
            'Only an explicit increase in administrative call/token ceilings is supported')
    require(all(r['status'] != 'pending' for r in ledger['requests'].values()),
            'Pending API requests prevent migration')
    updated_campaign, updated_ledger = copy.deepcopy(campaign), copy.deepcopy(ledger)
    updated_campaign.update(max_calls=calls, max_tokens=tokens)
    updated_ledger['limits'].update(calls=calls, tokens=tokens)
    updated_ledger['signature'] = stable_hash(
        {'limits': updated_ledger['limits'], 'prices': updated_ledger['prices']})
    # No prices, spending, unknown reservations, run caps, or start times change.
    preserved = {k: v for k, v in ledger.items() if k not in {'limits', 'signature'}}
    require(preserved == {k: v for k, v in updated_ledger.items()
                          if k not in {'limits', 'signature'}}, 'Ledger history changed')
    require(BudgetLedger.totals(ledger) == BudgetLedger.totals(updated_ledger),
            'Existing spending/accounting changed')
    return updated_campaign, updated_ledger


def migrate(campaign_path: Path, output: Path, receipt_dir: Path, *,
            calls: int, tokens: int, apply: bool = False) -> dict[str, Any]:
    campaign_path = campaign_path.resolve(strict=True)
    output, receipt_dir = output.resolve(), receipt_dir.resolve()
    original_bytes = campaign_path.read_bytes()
    campaign = json.loads(original_bytes)
    ledger_path = (campaign_path.parent / campaign['ledger']).resolve(strict=True)
    require(output != campaign_path and not output.exists() and not receipt_dir.exists(),
            'Fresh versioned manifest and receipt directory required')
    require(output.parent == campaign_path.parent,
            'Versioned manifest must preserve relative ledger resolution')
    with ExitStack() as stack:
        if apply:
            lock_paths = [ledger_path.with_name(ledger_path.name + '.paired-launch.lock'),
                          ledger_path.with_suffix('.native-batch.lock'),
                          ledger_path.with_suffix('.formal-dispatch.lock'),
                          ledger_path.with_suffix('.lock')]
            for path in lock_paths:
                lock = stack.enter_context(path.open('a+'))
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        before_bytes = ledger_path.read_bytes()
        before = json.loads(before_bytes)
        after_campaign, after = prepare(campaign, before, calls=calls, tokens=tokens)
        original_ref = {'path': str(campaign_path), 'sha256': sha256(original_bytes).hexdigest()}
        after_campaign['administrative_limit_revision'] = {
            'previous_campaign': original_ref,
            'receipt': str(receipt_dir / 'completed.json'),
            'scope': 'Call/token ceilings only; same USD authorization, ledger, prices and history',
        }
        require((output.parent / after_campaign['ledger']).resolve() == ledger_path,
                'Different ledger forbidden')
        receipt = {'schema_version': 1, 'applied': apply, 'previous_campaign': original_ref,
                   'new_campaign': str(output), 'ledger': str(ledger_path),
                   'before_limits': before['limits'], 'after_limits': after['limits'],
                   'before_ledger_sha256': sha256(before_bytes).hexdigest(),
                   'preserved_history_sha256': stable_hash({k: v for k, v in before.items()
                       if k not in {'limits', 'signature'}}),
                   'totals': BudgetLedger.totals(before), 'api_calls': 0}
        if not apply:
            return receipt
        require(campaign_path.read_bytes() == original_bytes, 'Campaign changed while preparing')
        # Persist recovery material before mutating either authoritative object.
        receipt_dir.mkdir(parents=True, exist_ok=False)
        (receipt_dir / 'ledger-before.json').write_bytes(before_bytes)
        atomic_json(receipt_dir / 'intent.json', receipt)
        with output.open('x') as stream:
            json.dump(after_campaign, stream, indent=2, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        directory = os.open(output.parent, os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        atomic_json(ledger_path, after)
        receipt['after_ledger_sha256'] = sha256(ledger_path.read_bytes()).hexdigest()
        receipt['new_campaign_sha256'] = sha256(output.read_bytes()).hexdigest()
        atomic_json(receipt_dir / 'completed.json', receipt)
        return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('campaign', 'output', 'receipt-dir'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--max-calls', type=int, required=True)
    parser.add_argument('--max-tokens', type=int, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    print(json.dumps(migrate(args.campaign, args.output, args.receipt_dir,
                             calls=args.max_calls, tokens=args.max_tokens, apply=args.apply), indent=2))


if __name__ == '__main__':
    main()
