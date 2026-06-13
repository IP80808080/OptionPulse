"""
TelegramDeliveryConsumer — flow.enriched → paid Telegram channel.

Posts to the paid channel only events that are paid-tier (tier_min == 1) AND whose
signal type is in the paid allowlist (reused from the paid emailer, not duplicated).
The B-DATA-1 source-clearance gate and the B-AI-1 advice-filter are applied inside
``TelegramChannelManager.post_to_paid_channel`` — the single enforcement point.

aiokafka is imported lazily inside ``run()`` so the module stays import/collection-safe
where the lib is absent (delivery CI image). A consumer can be injected for tests.
"""

from __future__ import annotations

import logging

from services.delivery.email.paid_alert_emailer import ALLOWED_SIGNAL_TYPES

from .channel_manager import TelegramChannelManager

log = logging.getLogger(__name__)

TOPIC = "flow.enriched"
GROUP_ID = "telegram-delivery"
PAID_SIGNAL_TYPES = ALLOWED_SIGNAL_TYPES


class TelegramDeliveryConsumer:
    def __init__(self, manager: TelegramChannelManager, consumer=None) -> None:
        self._manager = manager
        self._consumer = consumer

    async def run(self) -> None:
        consumer = self._consumer or self.build_consumer()
        owns = self._consumer is None
        if owns:
            await consumer.start()
        try:
            async for msg in consumer:
                await self._handle(msg.value)
        finally:
            if owns:
                await consumer.stop()

    async def _handle(self, event: dict) -> None:
        if event.get("tier_min") != 1:
            return
        if event.get("signal_type", "") not in PAID_SIGNAL_TYPES:
            return
        await self._manager.post_to_paid_channel(event)

    @staticmethod
    def build_consumer(kafka_servers: str = "localhost:9092"):
        import json

        from aiokafka import AIOKafkaConsumer  # type: ignore[import]

        return AIOKafkaConsumer(
            TOPIC,
            bootstrap_servers=kafka_servers,
            group_id=GROUP_ID,
            value_deserializer=lambda v: json.loads(v.decode()),
        )
