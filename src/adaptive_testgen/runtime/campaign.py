"""One explicit authorization manifest and ledger shared by every live track."""

from __future__ import annotations

import json
from pathlib import Path

from adaptive_testgen.runtime.budget import BudgetLedger, Prices


def load_campaign(path: Path) -> BudgetLedger:
    path = path.resolve(strict=True)
    config = json.loads(path.read_text())
    if config["model"] != "gpt-6-luna" or not 0 < config["max_usd"] <= 200:
        raise ValueError("Campaign exceeds the current authorized model/budget")
    ledger_path = (path.parent / config["ledger"]).resolve()
    return BudgetLedger(
        ledger_path,
        config["max_usd"],
        max_calls=config["max_calls"],
        max_tokens=config["max_tokens"],
        wall_seconds=config["wall_seconds"],
        prices=Prices(model=config["model"]),
    )
