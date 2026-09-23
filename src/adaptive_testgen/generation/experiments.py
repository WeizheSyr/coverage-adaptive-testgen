"""Explicit independent experiment matrix and same-state history interventions."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from adaptive_testgen.generation.engine import RunConfig
from adaptive_testgen.schema import stable_hash


def expand_matrix(
    base: RunConfig, variants: list[dict[str, Any]], *, repeats: int, budgets_usd: list[float]
) -> list[dict[str, Any]]:
    if repeats < 1 or not budgets_usd or any(b <= 0 for b in budgets_usd):
        raise ValueError("Positive repeats and budgets required")
    result = []
    for variant in variants:
        settings = {k: v for k, v in variant.items() if k != "name"}
        for repeat in range(repeats):
            for budget in budgets_usd:
                config = replace(
                    base, **settings, repeat=repeat, max_usd=budget, budget_label=f"usd-{budget:g}"
                )
                config.validate()
                result.append(asdict(config))
    ids = [stable_hash(row) for row in result]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate experiment cells")
    return result


def history_interventions(
    checkpoint: Path,
    *,
    historical_messages: list[dict[str, str]],
    relevant_messages: list[dict[str, str]],
) -> dict[str, Any]:
    """Export auditable fork inputs; caller must run each branch independently.

    Historical and relevant token matching is measured by the actual model tokenizer
    or usage pilot before a token-matched causal claim; byte equality is not token equality.
    """
    envelope = json.loads(checkpoint.read_text())
    state = envelope["state"]
    if envelope.get("sha256") != stable_hash(state):
        raise ValueError("Checkpoint checksum mismatch")
    if state.get("pending"):
        raise ValueError("Fork only at a committed coverage state")
    base = RunConfig(**state["config"])
    base = replace(base, initial_tests=state["suite"])
    configs = {}
    for label, messages in (
        ("clean", []),
        ("history", historical_messages),
        ("relevant", relevant_messages),
    ):
        if any(
            m.get("role") not in {"user", "assistant"} or not isinstance(m.get("content"), str)
            for m in messages
        ):
            raise ValueError("Intervention messages must be explicit user/assistant text")
        configs[label] = asdict(replace(base, history_seed=messages, intervention=label))
    return {
        "source_checkpoint_hash": envelope["sha256"],
        "common_suite_hash": stable_hash(state["suite"]),
        "common_coverage": state["coverage"],
        "runs": list(configs.values()),
        "interventions": list(configs),
        "token_matching": "unverified; required before a token-matched history-effect claim",
    }
