"""Cross-process reservation ledger. Unknown requests retain their reservation."""

from __future__ import annotations

import fcntl
import json
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from adaptive_testgen.runtime.storage import atomic_json
from adaptive_testgen.schema import Usage, stable_hash


class BudgetExhausted(RuntimeError):
    pass


@dataclass(frozen=True)
class Prices:
    model: str = "gpt-6-luna"
    input_per_million: float = 0.10
    output_per_million: float = 0.50
    cached_per_million: float = 0.01
    cache_write_per_million: float = 0.125
    source: str = "https://developers.openai.com/api/docs/models/gpt-6-luna"
    checked_on: str = "2026-09-23"

    def cost(self, usage: Usage) -> float:
        normal = max(0, usage.input_tokens - usage.cached_tokens - usage.cache_write_tokens)
        return (
            normal * self.input_per_million
            + usage.output_tokens * self.output_per_million
            + usage.cached_tokens * self.cached_per_million
            + usage.cache_write_tokens * self.cache_write_per_million
        ) / 1_000_000


class BudgetLedger:
    def __init__(
        self,
        path: Path,
        max_usd: float,
        *,
        max_calls: int = 10000,
        max_tokens: int = 100_000_000,
        wall_seconds: float = 86400,
        prices: Prices | None = None,
    ):
        if min(max_usd, max_calls, max_tokens, wall_seconds) <= 0:
            raise ValueError("Budget limits must be positive")
        self.path = path
        self.prices = prices or Prices()
        self.limits = {
            "usd": max_usd,
            "calls": max_calls,
            "tokens": max_tokens,
            "wall_seconds": wall_seconds,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        self.signature = stable_hash({"limits": self.limits, "prices": asdict(self.prices)})

    def _transaction(self, operation: Any) -> Any:
        with self.path.with_suffix(".lock").open("a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if self.path.exists():
                data = json.loads(self.path.read_text())
                if data["signature"] != self.signature:
                    raise ValueError("Budget configuration/price snapshot changed")
            else:
                data = {
                    "signature": self.signature,
                    "limits": self.limits,
                    "prices": asdict(self.prices),
                    "started_at": time.time(),
                    "requests": {},
                }
            result = operation(data)
            atomic_json(self.path, data)
            return result

    @staticmethod
    def totals(data: dict[str, Any]) -> dict[str, Any]:
        requests = list(data["requests"].values())
        actual = sum(r.get("actual_usd", 0) for r in requests)
        reserved = sum(r["reserved_usd"] for r in requests if r["status"] in ("pending", "unknown"))
        tokens = sum(r.get("actual_tokens", r["reserved_tokens"]) for r in requests)
        return {
            "actual_usd": actual,
            "reserved_usd": reserved,
            "accounted_tokens": tokens,
            "calls": len(requests),
            "unknown_calls": sum(r["status"] == "unknown" for r in requests),
            "overrun_usd": max(0, actual + reserved - data["limits"]["usd"]),
        }

    def configure_run(
        self, run_id: str, *, max_usd: float, max_tokens: int, max_calls: int, wall_seconds: float
    ) -> None:
        limits = {
            "usd": max_usd,
            "tokens": max_tokens,
            "calls": max_calls,
            "wall_seconds": wall_seconds,
        }
        if min(limits.values()) <= 0:
            raise ValueError("Per-run limits must be positive")

        def operation(data: dict[str, Any]) -> None:
            runs = data.setdefault("runs", {})
            if run_id in runs and runs[run_id]["limits"] != limits:
                raise ValueError("Per-run budget changed")
            runs.setdefault(run_id, {"limits": limits, "started_at": None})

        self._transaction(operation)

    def reserve(self, input_bound: int, output_bound: int, *, purpose: str, run_id: str) -> str:
        if input_bound < 0 or output_bound < 1:
            raise ValueError("Invalid token reservation")
        # Cache writes may cost more than ordinary input. No cache discount assumed.
        usd = (
            input_bound * max(self.prices.input_per_million, self.prices.cache_write_per_million)
            + output_bound * self.prices.output_per_million
        ) / 1_000_000

        def operation(data: dict[str, Any]) -> str:
            totals = self.totals(data)
            if (
                totals["actual_usd"] + totals["reserved_usd"] + usd > self.limits["usd"]
                or totals["calls"] >= self.limits["calls"]
                or totals["accounted_tokens"] + input_bound + output_bound > self.limits["tokens"]
                or time.time() - data["started_at"] >= self.limits["wall_seconds"]
            ):
                raise BudgetExhausted("Budget reservation refused")
            run = data.get("runs", {}).get(run_id)
            if run:
                if run["started_at"] is None:
                    run["started_at"] = time.time()
                subset = {
                    "limits": run["limits"],
                    "requests": {
                        k: v for k, v in data["requests"].items() if v["run_id"] == run_id
                    },
                }
                current = self.totals(subset)
                if (
                    current["actual_usd"] + current["reserved_usd"] + usd > run["limits"]["usd"]
                    or current["calls"] >= run["limits"]["calls"]
                    or current["accounted_tokens"] + input_bound + output_bound
                    > run["limits"]["tokens"]
                    or time.time() - run["started_at"] >= run["limits"]["wall_seconds"]
                ):
                    raise BudgetExhausted("Per-run budget reservation refused")
            request_id = uuid.uuid4().hex
            data["requests"][request_id] = {
                "status": "pending",
                "reserved_usd": usd,
                "reserved_tokens": input_bound + output_bound,
                "purpose": purpose,
                "run_id": run_id,
                "started_at": time.time(),
            }
            return request_id

        return str(self._transaction(operation))

    def settle(self, request_id: str, usage: Usage) -> None:
        def operation(data: dict[str, Any]) -> None:
            row = data["requests"][request_id]
            record = asdict(usage)
            if row["status"] == "completed":
                if row["usage"] != record:
                    raise ValueError("Conflicting settlement")
                return
            row.update(
                status="completed",
                settled_at=time.time(),
                actual_usd=self.prices.cost(usage),
                usage=record,
                actual_tokens=usage.input_tokens + usage.output_tokens,
            )

        self._transaction(operation)

    def unknown(self, request_id: str) -> None:
        def operation(data: dict[str, Any]) -> None:
            row = data["requests"][request_id]
            if row["status"] != "completed":
                row["status"] = "unknown"

        self._transaction(operation)

    def recover_run(self, run_id: str) -> None:
        def operation(data: dict[str, Any]) -> None:
            for row in data["requests"].values():
                if row["run_id"] == run_id and row["status"] == "pending":
                    row["status"] = "unknown"

        self._transaction(operation)

    def snapshot(self) -> dict[str, Any]:
        return dict(self._transaction(lambda data: {**data, "totals": self.totals(data)}))
