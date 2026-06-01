"""
Enrichment service entry point.

Consumes classified FlowEvents from flow.events, enriches each with
IV percentile, earnings proximity, and Form4 insider context, then
publishes EnrichedEvents to flow.enriched.

Falls back to dry-run (log only) when aiokafka is not installed or
Redpanda is unreachable — the enrichment logic can be exercised without
a live broker.

Usage:
    python -m services.enrichment.main
"""

from __future__ import annotations

import asyncio
import json
import logging
import signal

from .config import EnrichConfig
from .enricher import Enricher

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s  %(message)s",
)
log = logging.getLogger(__name__)


async def run(cfg: EnrichConfig) -> None:
    from services.ingestion.market_data.registry import get_provider

    provider = get_provider()
    enricher = Enricher(cfg, provider)

    log.info(
        "enrichment starting  vendor=%s  source=%s  sink=%s",
        provider.vendor_name,
        cfg.events_topic,
        cfg.enriched_topic,
    )

    await enricher.start()

    # ── Producer (shared pattern from ingestion/producer.py) ──────────────────
    from services.ingestion.producer import RawEventProducer

    producer = RawEventProducer(cfg.brokers, cfg.enriched_topic)
    await producer.start()

    # ── Consumer ───────────────────────────────────────────────────────────────
    consumer = None
    dry_run = False
    try:
        from aiokafka import AIOKafkaConsumer

        consumer = AIOKafkaConsumer(
            cfg.events_topic,
            bootstrap_servers=cfg.brokers,
            group_id="enrichment-service",
            auto_offset_reset="latest",
            value_deserializer=lambda b: json.loads(b.decode("utf-8")),
        )
        await consumer.start()
        log.info("consumer ready  topic=%s", cfg.events_topic)
    except ImportError:
        log.warning(
            "aiokafka not installed — dry-run mode "
            "(enrichment logic active, no Kafka I/O). "
            "pip install aiokafka to enable."
        )
        dry_run = True
    except Exception as exc:
        log.warning(
            "Redpanda unreachable (%s) — dry-run mode. "
            "Start Redpanda with: docker compose up -d redpanda",
            exc,
        )
        dry_run = True

    if dry_run:
        log.info("enrichment service running in dry-run mode — waiting for shutdown")
        await asyncio.Event().wait()
        return

    try:
        async for msg in consumer:
            flow_event: dict = msg.value
            try:
                enriched = await enricher.enrich(flow_event)
                await producer.send(enriched.to_dict())
                log.info(
                    "enriched  id=%s  ticker=%-6s  iv_pct=%.1f  dte=%s  form4=%d/%d",
                    enriched.id,
                    enriched.underlying,
                    enriched.iv_percentile,
                    enriched.days_to_earnings,
                    enriched.form4_buys_30d,
                    enriched.form4_sells_30d,
                )
            except Exception as exc:
                log.error("enrich failed for id=%s: %s", flow_event.get("id"), exc)
    finally:
        await consumer.stop()
        await producer.stop()
        await enricher.stop()


def main() -> None:
    cfg = EnrichConfig.from_env()

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    main_task = loop.create_task(run(cfg))

    def _shutdown(sig, _frame):
        log.info("enrichment: received %s — shutting down", sig.name)
        main_task.cancel()

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, _shutdown)

    try:
        loop.run_until_complete(main_task)
    except asyncio.CancelledError:
        pass
    finally:
        loop.close()


if __name__ == "__main__":
    main()
