"""No provider calls: bounded native transport and queued cancellation."""
import asyncio
import time

import pytest

from adaptive_testgen.baselines.coverup import Broker
from adaptive_testgen.baselines.coverup_worker import BrokerStopped, transport_timeout
from adaptive_testgen.generation.models import ReplayModel


def test_shared_monotonic_deadline_includes_queue_time(monkeypatch):
    monkeypatch.setattr(time, 'monotonic', lambda: 100.0)
    broker = Broker(ReplayModel([]), 'case', deadline=1900.0)
    config = {'deadline_monotonic': broker.deadline}
    assert broker.remaining() == transport_timeout(config) == 1800
    monkeypatch.setattr(time, 'monotonic', lambda: 1500.0)
    assert broker.remaining() == transport_timeout(config) == 400
    monkeypatch.setattr(time, 'monotonic', lambda: 1900.0)
    with pytest.raises(TimeoutError):
        broker.remaining()
    with pytest.raises(BrokerStopped):
        transport_timeout(config)


def test_missing_deadline_stays_bounded_and_invalid_deadline_rejected():
    assert transport_timeout({}) == 300
    assert Broker(ReplayModel([]), 'case').remaining() == 300
    for value in (float('inf'), float('nan')):
        with pytest.raises(ValueError):
            Broker(ReplayModel([]), 'case', deadline=value)
        with pytest.raises(ValueError):
            transport_timeout({'deadline_monotonic': value})


@pytest.mark.asyncio
async def test_deadline_cancels_queued_acquisition_without_submission():
    lock = asyncio.Lock()
    await lock.acquire()
    entered = asyncio.Event()
    cancelled = asyncio.Event()
    submitted = []

    class Queued:
        async def generate(self, *args, **kwargs):
            entered.set()
            try:
                async with lock:
                    submitted.append(kwargs)
            finally:
                cancelled.set()

    broker = Broker(Queued(), 'case', deadline=time.monotonic() + 0.05)
    task = asyncio.create_task(broker.request({'model': 'openai/gpt-6-luna', 'messages': []}))
    await entered.wait()
    with pytest.raises(TimeoutError):
        await task
    assert cancelled.is_set() and not submitted and not broker.pending
    assert broker.calls[0]['error_type'] == 'TimeoutError'
    lock.release()
    async with lock:
        pass


@pytest.mark.asyncio
async def test_expired_case_never_enters_model():
    model = ReplayModel([])
    broker = Broker(model, 'expired', deadline=time.monotonic() - 1)
    with pytest.raises(TimeoutError):
        await broker.request({'model': 'openai/gpt-6-luna', 'messages': []})
    assert not model.requests and not broker.pending
