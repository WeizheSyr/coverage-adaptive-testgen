import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from adaptive_testgen.runtime.budget import BudgetExhausted, BudgetLedger
from adaptive_testgen.runtime.storage import RunStore
from adaptive_testgen.schema import Usage


def test_reservations_concurrent_unknown_and_idempotent(tmp_path):
    ledger = BudgetLedger(tmp_path / "ledger.json", 0.001, max_calls=3)

    def reserve(_):
        try:
            return ledger.reserve(100, 100, purpose="test", run_id="r")
        except BudgetExhausted:
            return None

    with ThreadPoolExecutor(8) as pool:
        ids = [i for i in pool.map(reserve, range(8)) if i]
    assert len(ids) == 3
    ledger.settle(ids[0], Usage(10, 5))
    ledger.settle(ids[0], Usage(10, 5))
    ledger.recover_run("r")
    stats = ledger.snapshot()["totals"]
    assert stats["calls"] == 3 and stats["unknown_calls"] == 2
    assert stats["reserved_usd"] > 0
    assert stats["actual_usd"] == pytest.approx(0.0000035)


def test_checkpoint_lock_checksum_and_previous(tmp_path):
    with RunStore(tmp_path) as store:
        with pytest.raises(RuntimeError, match="writer"):
            RunStore(tmp_path)
        store.save({"iteration": 1})
        store.save({"iteration": 2})
        assert store.load(previous=True) == {"iteration": 1}
        data = json.loads((tmp_path / "checkpoint.json").read_text())
        data["state"]["iteration"] = 3
        (tmp_path / "checkpoint.json").write_text(json.dumps(data))
        with pytest.raises(ValueError, match="checksum"):
            store.load()
    with RunStore(tmp_path) as store:
        assert store.load(previous=True) == {"iteration": 1}


def test_per_run_limits_do_not_consume_other_runs(tmp_path):
    ledger = BudgetLedger(tmp_path / "ledger.json", 10)
    ledger.configure_run("a", max_usd=1, max_tokens=1000, max_calls=1, wall_seconds=100)
    ledger.reserve(100, 100, purpose="one", run_id="a")
    with pytest.raises(BudgetExhausted, match="Per-run"):
        ledger.reserve(100, 100, purpose="two", run_id="a")
    ledger.reserve(100, 100, purpose="other", run_id="b")
    assert ledger.snapshot()["totals"]["calls"] == 2
    with pytest.raises(ValueError, match="changed"):
        ledger.configure_run("a", max_usd=2, max_tokens=1000, max_calls=1, wall_seconds=100)


def test_campaign_resolves_one_shared_ledger(tmp_path):
    from adaptive_testgen.runtime.campaign import load_campaign

    config = tmp_path / "campaign.json"
    config.write_text(
        json.dumps(
            {
                "model": "gpt-6-luna",
                "max_usd": 200,
                "max_calls": 10000,
                "max_tokens": 100000000,
                "wall_seconds": 2592000,
                "ledger": "campaign/budget.json",
            }
        )
    )
    first, second = load_campaign(config), load_campaign(config)
    first.reserve(100, 50, purpose="primary", run_id="ours")
    second.reserve(100, 50, purpose="baseline", run_id="upstream")
    assert first.path == second.path
    assert first.snapshot()["totals"]["calls"] == 2
