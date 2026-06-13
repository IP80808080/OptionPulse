"""Tests for FounderPriorityQueue — priority ordering, trim-at-100, peek."""

import json

from services.delivery.founder.priority_queue import (
    MAX_QUEUE_ITEMS,
    QUEUE_KEY,
    FounderPriorityQueue,
    score_to_priority,
)


class FakeValkey:
    """Minimal in-memory Valkey supporting the sorted-set ops the queue uses."""

    def __init__(self) -> None:
        self._z: dict[str, dict[str, float]] = {}

    def zadd(self, key, mapping):
        z = self._z.setdefault(key, {})
        z.update(mapping)

    def zremrangebyrank(self, key, start, stop):
        z = self._z.get(key, {})
        items = sorted(z.items(), key=lambda kv: kv[1])  # rank 0 == lowest score
        n = len(items)
        s = start if start >= 0 else n + start
        e = stop if stop >= 0 else n + stop
        # Redis clamps out-of-range indexes; an empty range removes nothing.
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
            return [(member, score) for member, score in sub]
        return [member for member, _ in sub]

    def card(self, key):
        return len(self._z.get(key, {}))


def _event(signal_type: str, symbol: str = "NIFTY", strike: float = 22000.0) -> dict:
    return {"signal_type": signal_type, "symbol": symbol, "strike": strike}


def test_score_to_priority_bands():
    assert score_to_priority(100.001) == "URGENT"
    assert score_to_priority(70.001) == "HIGH"
    assert score_to_priority(40.001) == "NORMAL"
    assert score_to_priority(10.001) == "DIGEST"


def test_urgent_dequeued_before_normal_even_if_enqueued_later():
    q = FounderPriorityQueue(FakeValkey())
    q.enqueue(_event("OI_DRAIN"), "NORMAL")
    q.enqueue(_event("OI_VELOCITY"), "URGENT")

    event, priority = q.dequeue_highest()
    assert priority == "URGENT"
    assert event["signal_type"] == "OI_VELOCITY"


def test_full_priority_ordering():
    q = FounderPriorityQueue(FakeValkey())
    q.enqueue(_event("EXPIRY_SETUP"), "DIGEST")
    q.enqueue(_event("OI_DRAIN"), "NORMAL")
    q.enqueue(_event("OI_VELOCITY"), "URGENT")
    q.enqueue(_event("OI_SPIKE"), "HIGH")

    order = [q.dequeue_highest()[1] for _ in range(4)]
    assert order == ["URGENT", "HIGH", "NORMAL", "DIGEST"]


def test_queue_trims_to_max_items():
    fake = FakeValkey()
    q = FounderPriorityQueue(fake)
    for i in range(MAX_QUEUE_ITEMS + 1):
        q.enqueue(_event("OI_SPIKE", strike=float(i)), "NORMAL")

    assert fake.card(QUEUE_KEY) == MAX_QUEUE_ITEMS


def test_trim_drops_lowest_priority_first():
    fake = FakeValkey()
    q = FounderPriorityQueue(fake)
    # Fill with 100 URGENT, then push one DIGEST — the DIGEST is lowest and drops.
    for i in range(MAX_QUEUE_ITEMS):
        q.enqueue(_event("OI_VELOCITY", strike=float(i)), "URGENT")
    q.enqueue(_event("EXPIRY_SETUP", strike=99999.0), "DIGEST")

    assert fake.card(QUEUE_KEY) == MAX_QUEUE_ITEMS
    members = [json.loads(m) for m in fake.zrange(QUEUE_KEY, 0, -1)]
    assert all(m["signal_type"] == "OI_VELOCITY" for m in members)


def test_dequeue_empty_returns_none():
    q = FounderPriorityQueue(FakeValkey())
    assert q.dequeue_highest() is None


def test_peek_returns_top_n_without_removing():
    fake = FakeValkey()
    q = FounderPriorityQueue(fake)
    q.enqueue(_event("OI_DRAIN"), "NORMAL")
    q.enqueue(_event("OI_VELOCITY"), "URGENT")
    q.enqueue(_event("OI_SPIKE"), "HIGH")

    top = q.peek(2)
    assert [row["priority"] for row in top] == ["URGENT", "HIGH"]
    assert fake.card(QUEUE_KEY) == 3  # nothing removed
