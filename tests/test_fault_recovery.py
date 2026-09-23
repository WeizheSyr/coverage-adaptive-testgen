"""Offline fault injection at durability, cancellation, and acceptance boundaries."""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import textwrap
import threading
import time

import httpx
import pytest

from adaptive_testgen.generation import models
from adaptive_testgen.generation.engine import GenerationRun, RunConfig
from adaptive_testgen.generation.models import OpenAIResponsesModel, ReplayModel
from adaptive_testgen.runtime.budget import BudgetLedger
from adaptive_testgen.runtime.storage import RunStore
from adaptive_testgen.schema import Coverage, ExecutionResult


class InjectedCrash(BaseException):
    """Simulate abrupt control-flow termination without accidentally swallowing it."""


REPLY = "from subject import answer\ndef test_answer():\n    assert answer() == 42\n"


def response(text=REPLY, usage=None):
    return {"status": "completed", "output": [{"type": "message", "content": [
        {"type": "output_text", "text": text}
    ]}], "usage": usage if usage is not None else {"input_tokens": 30, "output_tokens": 12}}


@pytest.fixture
def subject(tmp_path):
    root = tmp_path / "subject"
    root.mkdir()
    (root / "subject.py").write_text("def answer():\n    return 42\n")
    return root


def test_killed_checkpoint_writer_keeps_valid_state_and_releases_lock(tmp_path):
    run = tmp_path / "run"
    ready = tmp_path / "ready"
    with RunStore(run) as store:
        store.save({"round": 1, "suite": {"test_one.py": "pass"}})
    program = textwrap.dedent('''
        import sys,time
        from pathlib import Path
        from adaptive_testgen.runtime import storage
        run,ready=map(Path,sys.argv[1:])
        def stop_before_replace(source,destination):
            ready.write_text("prepared")
            time.sleep(60)
        storage.os.replace=stop_before_replace
        with storage.RunStore(run) as store:
            store.save({"round":2,"suite":{"test_one.py":"pass","test_two.py":"pass"}})
    ''')
    process = subprocess.Popen([sys.executable, "-c", program, str(run), str(ready)])
    try:
        deadline = time.monotonic() + 10
        while not ready.exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(.01)
        assert ready.exists(), "Child never reached the prepared checkpoint crash boundary"
        with pytest.raises(RuntimeError, match="writer"):
            RunStore(run)
        process.kill()
        process.wait(timeout=5)
        with RunStore(run) as store:
            assert store.load() == {"round": 1, "suite": {"test_one.py": "pass"}}
            assert store.load(previous=True) == store.load()
            store.save({"round": 2, "suite": {"test_one.py": "pass", "test_two.py": "pass"}})
            assert store.load()["round"] == 2
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)


@pytest.mark.asyncio
@pytest.mark.parametrize("crash_status", ["received_usage_unverified", "received", "completed"])
async def test_durable_received_response_never_requires_second_http(tmp_path, monkeypatch, crash_status):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-canary")
    calls = []
    ledger = BudgetLedger(tmp_path / "ledger.json", 1)
    audit = tmp_path / "audit"
    original_write = models.atomic_json
    injected = False

    def crash_after_durable_write(path, record):
        nonlocal injected
        original_write(path, record)
        if record.get("status") == crash_status and not injected:
            injected = True
            raise InjectedCrash()

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json=response())

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        model = OpenAIResponsesModel(ledger, audit, client=client, retries=0)
        monkeypatch.setattr(models, "atomic_json", crash_after_durable_write)
        with pytest.raises(InjectedCrash):
            await model.generate([{"role": "user", "content": "test"}], run_id="r")
        monkeypatch.setattr(models, "atomic_json", original_write)
        restored = OpenAIResponsesModel(ledger, audit, client=client, retries=0)
        restored.recover("r")
        reply = await restored.generate([{"role": "user", "content": "test"}], run_id="r")
        restored.recover("r")
    assert reply.text == REPLY
    assert len(calls) == 1, "A complete durable response was unnecessarily sent again"
    snapshot = ledger.snapshot()
    assert snapshot["totals"]["calls"] == 1
    assert snapshot["totals"]["unknown_calls"] == 0
    assert snapshot["totals"]["accounted_tokens"] == 42


@pytest.mark.asyncio
async def test_crash_before_http_submission_preserves_conservative_reservation(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-canary")
    ledger = BudgetLedger(tmp_path / "ledger.json", 1)
    audit = tmp_path / "audit"
    calls = []
    original_write = models.atomic_json

    def crash_pending(path, record):
        original_write(path, record)
        if record.get("status") == "pending":
            raise InjectedCrash()

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json=response())

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        model = OpenAIResponsesModel(ledger, audit, client=client, retries=0)
        monkeypatch.setattr(models, "atomic_json", crash_pending)
        with pytest.raises(InjectedCrash):
            await model.generate([{"role": "user", "content": "test"}], run_id="r")
        assert not calls
        monkeypatch.setattr(models, "atomic_json", original_write)
        model.recover("r")
        first = ledger.snapshot()["totals"]
        assert first["unknown_calls"] == 1 and first["reserved_usd"] > 0
        await model.generate([{"role": "user", "content": "test"}], run_id="r")
    stats = ledger.snapshot()["totals"]
    assert len(calls) == 1 and stats["calls"] == 2 and stats["unknown_calls"] == 1
    assert stats["reserved_usd"] == first["reserved_usd"]


@pytest.mark.asyncio
async def test_http_cancellation_retains_unknown_spending(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-canary")
    entered = asyncio.Event()

    async def respond(request):
        entered.set()
        await asyncio.Event().wait()

    ledger = BudgetLedger(tmp_path / "ledger.json", 1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        model = OpenAIResponsesModel(ledger, tmp_path / "audit", client=client, retries=0)
        task = asyncio.create_task(model.generate([{"role": "user", "content": "test"}], run_id="r"))
        await asyncio.wait_for(entered.wait(), 5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    stats = ledger.snapshot()["totals"]
    assert stats["unknown_calls"] == 1 and stats["reserved_usd"] > 0
    assert stats["actual_usd"] == 0
    assert "offline-canary" not in (tmp_path / "ledger.json").read_text()


@pytest.mark.asyncio
@pytest.mark.parametrize("usage", [
    {"input_tokens": -10, "output_tokens": -5},
    {"input_tokens": 10, "output_tokens": 5, "input_tokens_details": {"cached_tokens": 20}},
    {"input_tokens": "10", "output_tokens": 5},
])
async def test_invalid_usage_cannot_create_budget_credit(tmp_path, monkeypatch, usage):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-canary")
    ledger = BudgetLedger(tmp_path / "ledger.json", 1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=response(usage=usage)))) as client:
        model = OpenAIResponsesModel(ledger, tmp_path / "audit", client=client, retries=0)
        with pytest.raises((ValueError, RuntimeError, TypeError)):
            await model.generate([{"role": "user", "content": "test"}], run_id="r")
    stats = ledger.snapshot()["totals"]
    assert stats["unknown_calls"] == 1 and stats["reserved_usd"] > 0
    assert stats["actual_usd"] == 0 and stats["accounted_tokens"] > 0
    records = [json.loads(p.read_text()) for p in (tmp_path / "audit").glob("*.json")]
    assert records[0]["response"]["usage"] == usage
    # Corrupt usage must not make an otherwise recoverable run impossible to open.
    model.recover("r")


@pytest.mark.asyncio
@pytest.mark.parametrize("worker_failure", [False, True])
async def test_cancellation_does_not_release_execution_slot_while_worker_alive(subject, tmp_path, worker_failure):
    run = GenerationRun(RunConfig(str(subject), "subject.py", "answer", python=sys.executable), ReplayModel([]), tmp_path / "run")
    entered = threading.Event()
    release = threading.Event()
    active = 0
    peak = 0
    lock = threading.Lock()

    def blocked_runner(*args):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        entered.set()
        release.wait(5)
        with lock:
            active -= 1
        if worker_failure:
            raise RuntimeError("worker failed during cancellation drain")
        return ExecutionResult("passed")

    run.runner.run = blocked_runner
    first = asyncio.create_task(run.execute({}, stable=False))
    assert await asyncio.to_thread(entered.wait, 2)
    first.cancel()
    second = asyncio.create_task(run.execute({}, stable=False))
    try:
        await asyncio.sleep(.1)
    finally:
        release.set()
        outcomes = await asyncio.gather(first, second, return_exceptions=True)
    assert isinstance(outcomes[0], asyncio.CancelledError), "Worker error replaced requested cancellation"
    assert peak == 1, "Cancellation released semaphore before the worker actually stopped"


@pytest.mark.asyncio
@pytest.mark.parametrize("commit_boundary", ["before", "after"])
async def test_crash_around_acceptance_checkpoint_never_double_counts(subject, tmp_path, monkeypatch, commit_boundary):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-canary")
    config = RunConfig(str(subject), "subject.py", "answer", python=sys.executable, max_rounds=1)
    ledger = BudgetLedger(tmp_path / "ledger.json", 1)
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json=response())

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        model = OpenAIResponsesModel(ledger, tmp_path / "audit", client=client, retries=0)
        run = GenerationRun(config, model, tmp_path / "run")
        real_save = run.save

        def crash_before_commit(store, state):
            if state["candidates"] and not state.get("result"):
                if commit_boundary == "after":
                    real_save(store, state)
                raise InjectedCrash()
            real_save(store, state)

        run.save = crash_before_commit
        with pytest.raises(InjectedCrash):
            await run.run()
        with RunStore(tmp_path / "run") as store:
            state = store.load()
            if commit_boundary == "before":
                assert state["pending"] is not None and not state["suite"]
            else:
                assert state["pending"] is None and len(state["suite"]) == 1
        result = await GenerationRun(config, model, tmp_path / "run").run()
        resumed = await GenerationRun(config, model, tmp_path / "run").run()
    assert result == resumed
    assert result["valid"] and result["accepted_count"] == 1
    assert len(result["candidates"]) == len(calls) == ledger.snapshot()["totals"]["calls"] == 1
    assert len(json.loads((tmp_path / "run/accepted_suite.json").read_text())) == 1


@pytest.mark.asyncio
async def test_failed_final_replay_invalidates_all_reported_coverage(subject, tmp_path):
    config = RunConfig(str(subject), "subject.py", "answer", python=sys.executable, max_rounds=1)
    run = GenerationRun(config, ReplayModel([REPLY]), tmp_path / "run")
    real_execute = run.execute
    stable_calls = 0

    async def final_failure(tests, *, stable):
        nonlocal stable_calls
        result = await real_execute(tests, stable=stable)
        if stable:
            stable_calls += 1
            if stable_calls == 2:
                result.outcome = "assertion"
                result.coverage.covered.clear()
        return result

    run.execute = final_failure
    result = await run.run()
    assert result["accepted_count"] == 1 and not result["valid"]
    assert not Coverage.from_dict(result["coverage"]).covered
    assert result["final_execution"]["outcome"] == "assertion"


@pytest.mark.asyncio
async def test_candidate_source_mutation_is_rejected_without_changing_original(subject, tmp_path):
    original = (subject / "subject.py").read_bytes()
    code = "from pathlib import Path\nimport subject\ndef test_mutate():\n    Path(subject.__file__).write_text('def answer(): return 0')\n"
    config = RunConfig(str(subject), "subject.py", "answer", python=sys.executable, max_rounds=1)
    result = await GenerationRun(config, ReplayModel([code]), tmp_path / "run").run()
    assert result["accepted_count"] == 0
    assert result["candidates"][0]["outcome"] == "runtime"
    assert (subject / "subject.py").read_bytes() == original
    assert not Coverage.from_dict(result["coverage"]).covered
