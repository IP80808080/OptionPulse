"""
FounderPriorityQueue — Valkey sorted-set priority queue for founder alerts.

Enriched founder-tier events are scored by priority band (URGENT > HIGH > NORMAL
> DIGEST) with a sub-millisecond timestamp tie-break, so the drain loop always
delivers the most urgent flow first. The queue is capped at 100 items; once full,
the lowest-priority (oldest, least-urgent) entry is dropped on the next enqueue.

Events are stored as the flattened ``EnrichedEvent.to_dict()`` payload (the same
dict shape that travels on ``flow.enriched`` and that ``FounderAlertRouter.route``
consumes), JSON-encoded as the sorted-set member.

NOTE (intentional deviation from the PLAYBOOK spec signature): the spec types
enqueue/dequeue in terms of ``EnrichedEvent`` objects, but the real wire format on
``flow.enriched`` is already a flattened dict and the router takes a dict — so this
queue operates on dicts to match the actual contract end-to-end.
"""

from __future__ import annotations

import json
import logging
import time

log = logging.getLogger(__name__)

PRIORITY_SCORES: dict[str, int] = {
    "URGENT": 100,
    "HIGH": 70,
    "NORMAL": 40,
    "DIGEST": 10,
}

QUEUE_KEY = "founder:alert:queue"
MAX_QUEUE_ITEMS = 100


def score_to_priority(score: float) -> str:
    """Map a sorted-set score back to its priority band.

    The timestamp tie-break addend (``time.time() / 1e12`` ~ 1.7e-3) is far smaller
    than the 30-point gap between bands, so flooring to the band base is exact.
    """
    if score >= PRIORITY_SCORES["URGENT"]:
        return "URGENT"
    if score >= PRIORITY_SCORES["HIGH"]:
        return "HIGH"
    if score >= PRIORITY_SCORES["NORMAL"]:
        return "NORMAL"
    return "DIGEST"


class FounderPriorityQueue:
    def __init__(self, valkey) -> None:
        self._valkey = valkey

    def enqueue(self, event: dict, priority: str) -> None:
        """Add an event at its priority band; trim the queue back to 100 items."""
        base = PRIORITY_SCORES.get(priority, PRIORITY_SCORES["NORMAL"])
        # Timestamp tie-break: later arrivals within a band sort ahead (newest-first),
        # while staying inside the band (addend << inter-band gap).
        score = base + time.time() / 1e12
        payload = json.dumps(event, sort_keys=True)
        self._valkey.zadd(QUEUE_KEY, {payload: score})
        # Keep only the top MAX_QUEUE_ITEMS by score; drop the lowest-ranked overflow.
        self._valkey.zremrangebyrank(QUEUE_KEY, 0, -(MAX_QUEUE_ITEMS + 1))

    def dequeue_highest(self) -> tuple[dict, str] | None:
        """Pop and return the highest-priority (event, priority), or None if empty."""
        result = self._valkey.zpopmax(QUEUE_KEY, 1)
        if not result:
            return None
        payload, score = result[0]
        priority = score_to_priority(float(score))
        return json.loads(payload), priority

    def peek(self, n: int = 5) -> list[dict]:
        """Return up to N highest-priority items without removing them (CLI status)."""
        rows = self._valkey.zrange(QUEUE_KEY, 0, n - 1, desc=True, withscores=True)
        out: list[dict] = []
        for payload, score in rows:
            out.append(
                {
                    "event": json.loads(payload),
                    "priority": score_to_priority(float(score)),
                    "score": float(score),
                }
            )
        return out
