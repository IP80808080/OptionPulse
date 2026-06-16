"""
SSE signal stream (FE1.2) — `GET /api/v1/signals/stream` (text/event-stream).

The dashboard's live feed (ADR-0025 chose SSE over WebSocket for the browser). The
route resolves the caller (`get_current_user` — anon → 401), opens a `flow.enriched`
consumer, and streams frames through `readers.stream_signal_events`, which:
  • gates EVERY event through `event_visible_to` BEFORE serialization — paid sees the
    core subset, trial sees only its EOD top-3 majors, trial_expired matches nothing
    (B-CMP-3); non-founder tiers are constrained to ToS-cleared sources (B-DATA-1);
  • re-resolves the caller's tier per event, so a lapsed paid / day-7-expired trial
    stops receiving paid data mid-stream (acceptance #4);
  • honours a bounded connection TTL → the client must reconnect (and re-auth).

`aiokafka` is lazy-imported inside the default consumer factory (absent from both the
fastapi venv and the CI image); the gating/serialization core is pure and lives in
`services.api.readers` (unit-tested via `asyncio.run`). `fastapi` is imported at module
top so the route test is `pytest.importorskip`-guarded. A factory injects the guard,
the `get_current_user` dependency, and a `consumer_factory` so the SSE loop is testable
with a fake async consumer and no live broker.
"""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from services.api import readers
from services.api.auth.tier_guard import TierGuard

_ENRICHED_TOPIC = "flow.enriched"
_STREAM_GROUP = "dashboard-sse"


def _default_consumer_factory():  # pragma: no cover - needs a live broker
    from aiokafka import AIOKafkaConsumer  # lazy: absent from the CI / fastapi image

    brokers = os.environ.get("REDPANDA_BROKERS", "localhost:9092")
    return AIOKafkaConsumer(
        _ENRICHED_TOPIC,
        group_id=_STREAM_GROUP,
        bootstrap_servers=brokers,
        enable_auto_commit=True,
    )


def create_stream_router(
    tier_guard: TierGuard,
    get_current_user,
    *,
    consumer_factory=_default_consumer_factory,
    ttl_s: float | None = 3600.0,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/signals", tags=["signals", "stream"])

    @router.get("/stream")
    async def stream(current_user=Depends(get_current_user)):
        user_id = current_user.user_id

        async def gen():
            consumer = consumer_factory()
            await consumer.start()
            try:
                async for frame in readers.stream_signal_events(
                    tier_guard, user_id, consumer, ttl_s=ttl_s
                ):
                    yield frame
            finally:
                await consumer.stop()

        return StreamingResponse(
            gen(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return router
