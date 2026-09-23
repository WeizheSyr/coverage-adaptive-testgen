"""Administrative limits never erase prior spending, reservations or run caps."""
import fcntl
import importlib.util
import json
from pathlib import Path

import pytest

from adaptive_testgen.runtime.budget import BudgetLedger
from adaptive_testgen.runtime.campaign import load_campaign
from adaptive_testgen.schema import Usage

SPEC = importlib.util.spec_from_file_location(
    'campaign_migration', Path(__file__).parents[1] / 'scripts/migrate-campaign-limits.py')
migration = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(migration)


def fixture(tmp_path):
    campaign = tmp_path / 'campaign.json'
    campaign.write_text(json.dumps({'campaign_id': 'original', 'authorization': 'USD200',
                                   'model': 'gpt-6-luna', 'max_usd': 200, 'max_calls': 10,
                                   'max_tokens': 100000, 'wall_seconds': 2592000,
                                   'ledger': 'ledger.json'}))
    ledger = load_campaign(campaign)
    ledger.configure_run('r', max_usd=.1, max_calls=5, max_tokens=10000, wall_seconds=1800)
    first = ledger.reserve(100, 100, purpose='fixture', run_id='r')
    ledger.settle(first, Usage(80, 30))
    ledger.reserve(100, 100, purpose='unknown', run_id='r')
    ledger.recover_run('r')
    return campaign, ledger.path, tmp_path / 'campaign-v2.json', tmp_path / 'receipt'


def test_preview_has_no_file_mutations(tmp_path):
    campaign, ledger, output, receipt = fixture(tmp_path)
    before = {p: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()}
    result = migration.migrate(campaign, output, receipt, calls=20, tokens=200000)
    assert not result['applied'] and not output.exists() and not receipt.exists()
    assert {p: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()} == before


def test_migration_preserves_complete_history_and_unknown_reservations(tmp_path):
    campaign, ledger, output, receipt = fixture(tmp_path)
    old_manifest, old_bytes = campaign.read_bytes(), ledger.read_bytes()
    before = json.loads(old_bytes)
    result = migration.migrate(campaign, output, receipt, calls=20, tokens=200000, apply=True)
    after = json.loads(ledger.read_text())
    assert result['applied'] and result['api_calls'] == 0
    assert campaign.read_bytes() == old_manifest
    assert (receipt / 'ledger-before.json').read_bytes() == old_bytes
    for key in before.keys() - {'limits', 'signature'}:
        assert after[key] == before[key]
    assert after['limits'] == {**before['limits'], 'calls': 20, 'tokens': 200000}
    assert BudgetLedger.totals(before) == BudgetLedger.totals(after)
    assert BudgetLedger.totals(after)['unknown_calls'] == 1
    assert BudgetLedger.totals(after)['reserved_usd'] > 0
    fresh = load_campaign(output)
    assert fresh.path == ledger and fresh.snapshot()['totals']['calls'] == 2
    with pytest.raises(ValueError, match='configuration/price'):
        load_campaign(campaign).snapshot()
    with pytest.raises(ValueError, match='Fresh versioned'):
        migration.migrate(campaign, output, receipt, calls=30, tokens=300000, apply=True)


@pytest.mark.parametrize('kind', ['paired', 'native', 'formal', 'transaction'])
def test_active_batch_or_transaction_lock_blocks_mutation(tmp_path, kind):
    campaign, ledger, output, receipt = fixture(tmp_path)
    paths = {'paired': ledger.with_name(ledger.name + '.paired-launch.lock'),
             'native': ledger.with_suffix('.native-batch.lock'),
             'formal': ledger.with_suffix('.formal-dispatch.lock'),
             'transaction': ledger.with_suffix('.lock')}
    original = ledger.read_bytes()
    with paths[kind].open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            migration.migrate(campaign, output, receipt, calls=20, tokens=200000, apply=True)
    assert ledger.read_bytes() == original and not output.exists() and not receipt.exists()


def test_pending_requests_block_even_without_batch_lock(tmp_path):
    campaign, ledger, output, receipt = fixture(tmp_path)
    load_campaign(campaign).reserve(10, 10, purpose='active', run_id='r')
    original = ledger.read_bytes()
    with pytest.raises(ValueError, match='Pending'):
        migration.migrate(campaign, output, receipt, calls=20, tokens=200000, apply=True)
    assert ledger.read_bytes() == original and not output.exists()


@pytest.mark.parametrize('calls,tokens', [(9, 200000), (20, 99999), (10, 100000), (True, 200000)])
def test_only_explicit_positive_increases(tmp_path, calls, tokens):
    campaign, ledger, output, receipt = fixture(tmp_path)
    with pytest.raises(ValueError, match='explicit increase'):
        migration.migrate(campaign, output, receipt, calls=calls, tokens=tokens)


def test_different_ledger_directory_and_changed_signature_rejected(tmp_path):
    campaign, ledger, output, receipt = fixture(tmp_path)
    with pytest.raises(ValueError, match='relative ledger'):
        migration.migrate(campaign, tmp_path / 'other' / 'v2.json', receipt, calls=20, tokens=200000)
    data = json.loads(ledger.read_text())
    data['prices']['input_per_million'] = 0
    ledger.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='binding'):
        migration.migrate(campaign, output, receipt, calls=20, tokens=200000)
