"""
EnrichmentConsumer — bridges flow.events → flow.enriched (P2.1).

Reads each classified FlowEvent off Redpanda `flow.events`, runs it through the
`IndianContextEnricher`, and republishes the enriched payload to `flow.enriched`
for the delivery layer. Enrichment is non-blocking by contract (B-AI-2): if the
enricher raises, the consumer still forwards the original event with empty
context rather than dropping a real signal.
"""

from __future__ import annotations

import json
import logging

from .indian_context import EnrichedEvent, IndianContextEnricher

log = logging.getLogger(__name__)

IN_TOPIC = "flow.events"
OUT_TOPIC = "flow.enriched"
GROUP_ID = "enrichment-service"


class EnrichmentConsumer:
    def __init__(
        self,
        enricher: IndianContextEnricher,
        kafka_servers: str = "localhost:9092",
    ) -> None:
        self._enricher = enricher
        self._kafka_servers = kafka_servers

    async def run(self) -> None:
        from aiokafka import (  # type: ignore[import]
            AIOKafkaConsumer,
            AIOKafkaProducer,
        )

        consumer = AIOKafkaConsumer(
            IN_TOPIC,
            bootstrap_servers=self._kafka_servers,
            group_id=GROUP_ID,
            value_deserializer=lambda v: json.loads(v.decode()),
        )
        producer = AIOKafkaProducer(bootstrap_servers=self._kafka_servers)
        await consumer.start()
        await producer.start()
        log.info("enrichment-consumer started %s → %s", IN_TOPIC, OUT_TOPIC)
        try:
            async for msg in consumer:
                await self._handle(producer, msg.value)
        finally:
            await consumer.stop()
            await producer.stop()

    async def _handle(self, producer, event: dict) -> None:
        """Enrich one event and forward it; never drop on enrichment failure."""
        try:
            enriched = await self._enricher.enrich(event)
            payload = enriched.to_dict()
        except Exception:
            log.exception(
                "enrichment failed signal=%s — forwarding unenriched",
                event.get("signal_type", ""),
            )
            payload = EnrichedEvent(base=event).to_dict()
        key = str(payload.get("symbol", "")).encode()
        await producer.send(OUT_TOPIC, json.dumps(payload).encode(), key=key)
