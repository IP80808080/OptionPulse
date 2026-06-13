"""Tests for FounderAlertEngine — tier gating, dedup, drain routing, metrics."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

from services.delivery.founder.engine import FounderAlertEngine
from services.delivery.founder.priority_queue import FounderPriorityQueue


class FakeValkey:
    """In-memory Valkey supporting both string (dedup) and sorted-set (queue) ops."""

    def __init__(self) -> None:
        self._kv: dict[str, str] = {}
        self._z: dict[str, dict[str, float]] = {}

    # string ops (dedup)
    def get(self, key):
        return self._kv.get(key)

    def set(self, key, value, ex=None):
        self._kv[key] = value

    # sorted-set ops (queue)
    def zadd(self, key, mapping):
        self._z.setdefault(key, {}).update(mapping)

    def zremrangebyrank(self, key, start, stop):
        z = self._z.get(key, {})
        items = sorted(z.items(), key=lambda kv: kv[1])
        n = len(items)
        s = start if start >= 0 else n + start
        e = stop if stop >= 0 else n + stop
        s = max(s, 0)
        if e < 0 or s > e:
            return
        e = min(e, n - 1)
        for member, _ in items[s : e + 1]:
            del z[member]

    def zpopmax(self, key, count=1):
        z = self._z.get(key, {})
        if not z:
            return []
        items = sorted(z.items(), key=lambda kv: kv[1], reverse=True)
        popped = items[:count]
        for member, _ in popped:
            del z[member]
        return [(member, score) for member, score in popped]

    def zrange(self, key, start, end, desc=False, withscores=False):
        z = self._z.get(key, {})
        items = sorted(z.items(), key=lambda kv: kv[1], reverse=desc)
        sub = items[start:] if end == -1 else items[start : end + 1]
        if withscores:
            return list(sub)
        return [member for member, _ in sub]

    def card(self, key):
        return len(self._z.get(key, {}))


class FakeMsg:
    def __init__(self, value: dict) -> None:
        self.value = value


class FakeConsumer:
    """Async-iterable over a finite list of messages (StopAsyncIteration ends it)."""

    def __init__(self, msgs) -> None:
        self._msgs = list(msgs)

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self._msgs:
            raise StopAsyncIteration
        return self._msgs.pop(0)


def _event(signal_type: str, tier_min: int = 0, symbol: str = "NIFTY", strike: float = 22000.0) -> dict:
    return {
        "signal_type": signal_type,
        "symbol": symbol,
        "strike": strike,
        "tier_min": tier_min,
        "confidence": 80.0,
    }


def _engine(consumer=None, valkey=None, router=None):
    valkey = valkey or FakeValkey()
    queue = FounderPriorityQueue(valkey)
    if router is None:
        router = MagicMock()
        router.route = AsyncMock()
    return FounderAlertEngine(router=router, queue=queue, consumer=consumer, valkey=valkey)


def test_consume_enqueues_only_tier0_events():
    fake = FakeValkey()
    consumer = FakeConsumer(
        [
            FakeMsg(_event("OI_SPIKE", tier_min=0, strike=22000.0)),
            FakeMsg(_event("DELIVERY_SPIKE", tier_min=1, strike=22100.0)),  # paid — skip
            FakeMsg(_event("OI_VELOCITY", tier_min=0, strike=22200.0)),
        ]
    )
    engine = _engine(consumer=consumer, valkey=fake)
    asyncio.run(engine.consume_from_kafka())

    from services.delivery.founder.priority_queue import QUEUE_KEY

    assert fake.card(QUEUE_KEY) == 2  # only the two tier_min=0 events


def test_drain_routes_highest_via_router():
    engine = _engine()
    engine._queue.enqueue(_event("OI_VELOCITY"), "URGENT")

    delivered = asyncio.run(engine._drain_once())

    assert delivered is True
    engine._router.route.assert_awaited_once()
    routed = engine._router.route.await_args[0][0]
    assert routed["signal_type"] == "OI_VELOCITY"


def test_drain_empty_returns_false():
    engine = _engine()
    assert asyncio.run(engine._drain_once()) is False
    engine._router.route.assert_not_awaited()


def test_dedup_skips_repeat_and_counts():
    fake = FakeValkey()
    ev = _event("OI_SPIKE", strike=22000.0)
    consumer = FakeConsumer([FakeMsg(dict(ev)), FakeMsg(dict(ev))])  # same signal twice
    engine = _engine(consumer=consumer, valkey=fake)
    asyncio.run(engine.consume_from_kafka())

    from services.delivery.founder.priority_queue import QUEUE_KEY

    assert engine.deduped_count == 1
    assert fake.card(QUEUE_KEY) == 1  # duplicate never enqueued


def test_sent_metrics_increment_per_channel():
    engine = _engine()
    engine._queue.enqueue(_event("OI_VELOCITY"), "URGENT")  # URGENT -> 3 channels
    asyncio.run(engine._drain_once())

    assert engine.sent_count == 3
    assert engine.sent_by_channel_priority[("whatsapp", "URGENT")] == 1
    assert engine.sent_by_channel_priority[("telegram", "URGENT")] == 1
    assert engine.sent_by_channel_priority[("desktop", "URGENT")] == 1


def test_normal_priority_routes_single_channel():
    engine = _engine()
    engine._queue.enqueue(_event("SECTOR_ROTATION"), "NORMAL")  # NORMAL -> telegram only
    asyncio.run(engine._drain_once())

    assert engine.sent_count == 1
    assert engine.sent_by_channel_priority[("telegram", "NORMAL")] == 1
