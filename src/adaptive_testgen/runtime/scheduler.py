"""Bounded independent task scheduling; task failures remain explicit records."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any


async def run_tasks(
    tasks: list[tuple[str, Callable[[], Awaitable[dict[str, Any]]]]], concurrency: int = 2
) -> list[dict[str, Any]]:
    if concurrency < 1:
        raise ValueError("concurrency must be positive")
    ids = [key for key, _ in tasks]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate task IDs")
    semaphore = asyncio.Semaphore(concurrency)

    async def one(key: str, operation: Callable[[], Awaitable[dict[str, Any]]]) -> dict[str, Any]:
        async with semaphore:
            try:
                return {"task_id": key, "status": "completed", "result": await operation()}
            except Exception as error:
                # Do not swallow cancellation/KeyboardInterrupt and never print credential-bearing reprs.
                return {"task_id": key, "status": "failed", "error_type": type(error).__name__}

    return list(await asyncio.gather(*(one(key, op) for key, op in tasks)))
