import asyncio

import pytest

from adaptive_testgen.runtime.scheduler import run_tasks


@pytest.mark.asyncio
async def test_concurrency_limit_and_failure_accounting():
    active = 0
    peak = 0

    async def task():
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return {"done": True}

    async def fail():
        raise ValueError("do not include raw error secrets")

    results = await run_tasks([(str(i), task) for i in range(7)] + [("bad", fail)], 2)
    assert peak == 2
    assert sum(r["status"] == "completed" for r in results) == 7
    assert results[-1] == {"task_id": "bad", "status": "failed", "error_type": "ValueError"}
    with pytest.raises(ValueError, match="Duplicate"):
        await run_tasks([("a", task), ("a", task)])
