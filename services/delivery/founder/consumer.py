"""
FounderAlertConsumer — reads enriched events from Redpanda flow.enriched and
routes founder-tier (tier_min == 0) signals through FounderAlertRouter.

Muted signal types (set by Telegram "Mute 1h" button) are silently skipped.
"""

from __future__ import annotations

import asyncio
import json
import logging

from .router import FounderAlertRouter

log = logging.getLogger(__name__)

TOPIC = "flow.enriched"
GROUP_ID = "founder-alert-consumer"


class FounderAlertConsumer:
    def __init__(
        self,
        router: FounderAlertRouter,
        kafka_servers: str = "localhost:9092",
    ) -> None:
        self._router = router
        self._kafka_servers = kafka_servers

    async def run(self) -> None:
        from aiokafka import AIOKafkaConsumer  # type: ignore[import]

        consumer = AIOKafkaConsumer(
            TOPIC,
            bootstrap_servers=self._kafka_servers,
            group_id=GROUP_ID,
            value_deserializer=lambda v: json.loads(v.decode()),
        )
        await consumer.start()
        log.info("founder-alert-consumer started topic=%s", TOPIC)
        try:
            async for msg in consumer:
                await self._handle(msg.value)
        finally:
            await consumer.stop()

    async def _handle(self, event: dict) -> None:
        tier_min = event.get("tier_min", 1)
        if tier_min != 0:
            return

        signal_type = event.get("signal_type", "")
        telegram_bot = self._router.telegram_bot
        if telegram_bot and telegram_bot.check_muted(signal_type):
            log.debug("muted signal_type=%s skipped", signal_type)
            return

        try:
            await self._router.route(event)
            log.info(
                "routed signal=%s symbol=%s",
                signal_type,
                event.get("symbol", ""),
            )
        except Exception:
            log.exception("route failed signal=%s", signal_type)
