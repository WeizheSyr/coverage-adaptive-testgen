#!/usr/bin/env python3
"""Read-only verification of one administrative revision and preserved history."""
from __future__ import annotations

import argparse
import copy
import json
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from typing import Any

from adaptive_testgen.runtime.budget import BudgetLedger, Prices
from adaptive_testgen.schema import stable_hash


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify(campaign_path: Path, original_path: Path) -> dict[str, Any]:
    """The caller must bind original_path to its already-authorized campaign."""
    campaign_path = campaign_path.resolve(strict=True)
    original_path = original_path.resolve(strict=True)
    files: dict[str, str] = {}

    def read(path: Path, expected: str | None = None) -> Any:
        path = path.resolve(strict=True)
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        require(expected is None or expected == digest, 'Changed revision evidence: ' + str(path))
        files[str(path)] = digest
        return json.loads(raw)

    current = read(campaign_path)
    revision = current['administrative_limit_revision']
    reference = revision['previous_campaign']
    require(Path(reference['path']).resolve() == original_path, 'Wrong authorized predecessor')
    old = read(original_path, reference['sha256'])
    require('administrative_limit_revision' not in old, 'Only one revision from the authorized original is supported')
    require(campaign_path.parent == original_path.parent and campaign_path != original_path,
            'Revision must use a new sibling manifest')
    ledger_path = (campaign_path.parent / current['ledger']).resolve(strict=True)
    require(ledger_path == (original_path.parent / old['ledger']).resolve(strict=True), 'Different ledger')
    receipt_path = Path(revision['receipt']).resolve(strict=True)
    receipt = read(receipt_path)
    require(receipt['applied'] is True and receipt['api_calls'] == 0, 'No completed offline migration')
    require(receipt['previous_campaign'] == reference and
            Path(receipt['new_campaign']).resolve() == campaign_path and
            receipt['new_campaign_sha256'] == files[str(campaign_path)] and
            Path(receipt['ledger']).resolve() == ledger_path, 'Receipt binding differs')
    before = read(receipt_path.parent / 'ledger-before.json', receipt['before_ledger_sha256'])
    require(old['model'] == current['model'] == 'gpt-6-luna' and 0 < old['max_usd'] <= 200,
            'Wrong authorized model or USD ceiling')
    expected_campaign = copy.deepcopy(old)
    expected_campaign.update(max_calls=current['max_calls'], max_tokens=current['max_tokens'],
                             administrative_limit_revision=revision)
    require(current == expected_campaign, 'Revision changed more than call/token ceilings')
    for key in ('max_calls', 'max_tokens'):
        require(type(current[key]) is int and current[key] >= old[key], 'Invalid administrative ceiling')
    require(any(current[k] > old[k] for k in ('max_calls', 'max_tokens')), 'No limit increase')
    limits = {'usd': old['max_usd'], 'calls': old['max_calls'], 'tokens': old['max_tokens'],
              'wall_seconds': old['wall_seconds']}
    require(before['limits'] == limits == receipt['before_limits'], 'Original limits differ')
    require(before['prices'] == asdict(Prices(model=old['model'])) and
            before['signature'] == stable_hash({'limits': limits, 'prices': before['prices']}),
            'Original prices/signature differ')
    require(all(r['status'] != 'pending' for r in before['requests'].values()), 'Migration occurred with pending requests')
    preserved = {k: v for k, v in before.items() if k not in {'limits', 'signature'}}
    require(stable_hash(preserved) == receipt['preserved_history_sha256'] and
            BudgetLedger.totals(before) == receipt['totals'], 'Original history or totals differ')
    after = copy.deepcopy(before)
    after['limits'].update(calls=current['max_calls'], tokens=current['max_tokens'])
    after['signature'] = stable_hash({'limits': after['limits'], 'prices': after['prices']})
    require(after['limits'] == receipt['after_limits'], 'New limits differ')
    # The migration uses atomic_json with exactly this encoding, without a newline.
    encoded = json.dumps(after, sort_keys=True, indent=2, allow_nan=False).encode()
    require(sha256(encoded).hexdigest() == receipt['after_ledger_sha256'], 'Migrated ledger changed historical state')
    live = read(ledger_path)
    live_observation = {'path': str(ledger_path), 'sha256': files.pop(str(ledger_path))}
    require(live['limits'] == after['limits'] and live['signature'] == after['signature'], 'Live ledger binding differs')
    for key in before.keys() - {'limits', 'signature', 'requests', 'runs'}:
        require(live.get(key) == before[key], 'Live campaign metadata changed: ' + key)
    for key, row in before['requests'].items():
        require(live['requests'].get(key) == row, 'Historical request or unknown reservation changed: ' + key)
    for key, row in before['runs'].items():
        require(live['runs'].get(key) == row, 'Historical run caps/start changed: ' + key)
    return {'verified': True, 'scope': 'single_revision_preserved_history_not_launch_authorization',
            'ledger': str(ledger_path), 'before_limits': limits, 'after_limits': after['limits'],
            'preserved_requests': len(before['requests']), 'preserved_runs': len(before['runs']),
            'live_totals': BudgetLedger.totals(live), 'live_ledger_observation': live_observation,
            'evidence_files': files, 'api_calls': 0,
            'limits': 'Caller must bind the authorized predecessor, hold the batch lock, and separately check live headroom, expiry and no pending requests. New spending is allowed; old history must remain unchanged.'}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign', required=True, type=Path)
    parser.add_argument('--authorized-original', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.campaign, args.authorized_original), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
