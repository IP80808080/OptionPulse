"""
FounderAlertEngine — end-to-end founder alert pipeline (P3.1).

Wires the P0.7 founder delivery stack into a production loop:

  flow.enriched ──consume──▶ tier_min==0 filter ──▶ 30-min dedup ──▶ priority queue
                                                                          │
                                                            drain (1s) ───┘──▶ FounderAlertRouter.route

Two concurrent tasks (``run`` gathers both):
  1. consume_from_kafka(): reads flow.enriched, keeps founder-tier (tier_min == 0)
     events, drops 30-min duplicates, and enqueues the rest by priority band.
  2. drain_queue(): pops the highest-priority event every second and routes it.

Deduplication uses a dedicated ``founder:engine:dedup:`` Valkey namespace so it
never collides with the router's own ``founder:alert:dedup:`` safety-net key — the
engine de-dupes on *arrival* (keeping the queue clean) while the router de-dupes on
*delivery*. Both layers coexist.

Observability: Prometheus counters ``founder_alerts_sent_total{channel, priority}``
and ``founder_alerts_deduped_total``. ``prometheus_client`` is optional (absent in
the delivery CI image), so the counters are guarded; plain integer mirrors on the
instance (``sent_count`` / ``deduped_count`` / ``sent_by_channel_priority``) make the
behaviour assertable without the dependency.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from .priority_queue import FounderPriorityQueue
from .router import CHANNEL_MAP, PRIORITY_MAP

if TYPE_CHECKING:
    from .router import FounderAlertRouter

try:
    from prometheus_client import Counter  # type: ignore[import]
except ImportError:  # prometheus_client absent in the delivery CI image
    Counter = None  # type: ignore[assignment,misc]

log = logging.getLogger(__name__)

TOPIC = "flow.enriched"
GROUP_ID = "founder-alert-engine"
DRAIN_INTERVAL_SECONDS = 1.0
DEDUP_TTL_SECONDS = 1800  # 30 minutes

_alerts_sent = (
    Counter(
        "founder_alerts_sent_total",
        "Founder alerts delivered, by channel and priority",
        ["channel", "priority"],
    )
    if Counter
    else None
)
_alerts_deduped = (
    Counter(
        "founder_alerts_deduped_total",
        "Founder alerts dropped as duplicates within the dedup TTL",
    )
    if Counter
    else None
)


class FounderAlertEngine:
    def __init__(
        self,
        router: "FounderAlertRouter",
        queue: FounderPriorityQueue,
        consumer=None,
        valkey=None,
    ) -> None:
        self._router = router
        self._queue = queue
        self._consumer = consumer  # async-iterable yielding msgs with a .value dict
        self._valkey = valkey
        self._running = False

        # Plain-int metric mirrors (dependency-free, assertable in tests).
        self.sent_count = 0
        self.deduped_count = 0
        self.sent_by_channel_priority: dict[tuple[str, str], int] = {}

    async def run(self) -> None:
        """Run consume + drain concurrently until cancelled."""
        self._running = True
        try:
            await asyncio.gather(self.consume_from_kafka(), self.drain_queue())
        finally:
            self._running = False

    async def consume_from_kafka(self) -> None:
        """Read flow.enriched, keep founder-tier events, dedup, enqueue by priority."""
        async for msg in self._consumer:
            event = msg.value  # already deserialized to a dict
            if event.get("tier_min", 1) != 0:
                continue  # B-CMP-3: founder tier only
            if self._is_duplicate(event):
                self._record_deduped(event)
                continue
            priority = PRIORITY_MAP.get(event.get("signal_type", ""), "NORMAL")
            self._queue.enqueue(event, priority)

    async def drain_queue(self) -> None:
        """Pop the highest-priority event each cycle and route it."""
        while self._running:
            await self._drain_once()
            await asyncio.sleep(DRAIN_INTERVAL_SECONDS)

    async def _drain_once(self) -> bool:
        """Route a single highest-priority event. Returns True if one was delivered."""
        item = self._queue.dequeue_highest()
        if item is None:
            return False
        event, priority = item
        await self._router.route(event)
        self._record_sent(priority)
        return True

    # ── dedup ────────────────────────────────────────────────────────────────

    def _is_duplicate(self, event: dict) -> bool:
        """True if this signal was seen within DEDUP_TTL_SECONDS; else mark it seen."""
        if self._valkey is None:
            return False
        key = self._dedup_key(event)
        if self._valkey.get(key):
            return True
        self._valkey.set(key, "1", ex=DEDUP_TTL_SECONDS)
        return False

    @staticmethod
    def _dedup_key(event: dict) -> str:
        return (
            f"founder:engine:dedup:{event.get('signal_type', '')}"
            f":{event.get('symbol', '')}"
            f":{event.get('strike', '')}"
        )

    # ── metrics ──────────────────────────────────────────────────────────────

    def _record_sent(self, priority: str) -> None:
        for channel in CHANNEL_MAP.get(priority, []):
            self.sent_count += 1
            key = (channel, priority)
            self.sent_by_channel_priority[key] = self.sent_by_channel_priority.get(key, 0) + 1
            if _alerts_sent:
                _alerts_sent.labels(channel=channel, priority=priority).inc()

    def _record_deduped(self, event: dict) -> None:
        self.deduped_count += 1
        if _alerts_deduped:
            _alerts_deduped.inc()
        log.debug(
            "deduped signal=%s symbol=%s",
            event.get("signal_type", ""),
            event.get("symbol", ""),
        )

    @staticmethod
    def build_consumer(kafka_servers: str = "localhost:9092"):
        """Build a real AIOKafkaConsumer for flow.enriched (lazy import — keeps the
        module collection-safe where aiokafka is not installed)."""
        import json

        from aiokafka import AIOKafkaConsumer  # type: ignore[import]

        return AIOKafkaConsumer(
            TOPIC,
            bootstrap_servers=kafka_servers,
            group_id=GROUP_ID,
            value_deserializer=lambda v: json.loads(v.decode()),
        )
