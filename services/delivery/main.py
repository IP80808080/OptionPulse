"""
Delivery service entry point.

Consumes EnrichedEvents from flow.enriched, runs each through the
FilterEngine, and fans out matches to Discord/Telegram channels.

Falls back to dry-run (log only) when aiokafka is not installed or
Redpanda is unreachable — the filter logic can be exercised without
a live broker.

Usage:
    python -m services.delivery.main
"""

from __future__ import annotations

import asyncio
import json
import logging
import signal

from .config import DeliveryConfig
from .fan_out import FanOut
from .filter_engine import FilterEngine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s  %(message)s",
)
log = logging.getLogger(__name__)


async def run(cfg: DeliveryConfig) -> None:
    engine = FilterEngine(cfg.filters)
    fan_out = FanOut(cfg)
    filters_by_id = {f.filter_id: f for f in cfg.filters}

    log.info(
        "delivery starting  topic=%s  filters=%d",
        cfg.enriched_topic,
        len(cfg.filters),
    )

    consumer = None
    dry_run = False
    try:
        from aiokafka import AIOKafkaConsumer

        consumer = AIOKafkaConsumer(
            cfg.enriched_topic,
            bootstrap_servers=cfg.brokers,
            group_id=cfg.group_id,
            auto_offset_reset="latest",
            value_deserializer=lambda b: json.loads(b.decode("utf-8")),
        )
        await consumer.start()
        log.info("consumer ready  topic=%s", cfg.enriched_topic)
    except ImportError:
        log.warning(
            "aiokafka not installed — dry-run mode "
            "(filter logic active, no Kafka I/O). "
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
        log.info("delivery service running in dry-run mode — waiting for shutdown")
        await asyncio.Event().wait()
        return

    try:
        async for msg in consumer:
            event: dict = msg.value
            try:
                matches = engine.match(event)
                if matches:
                    log.info(
                        "alert  id=%s  ticker=%-6s  prem=$%.0f  cls=%-6s  matched=%d",
                        event.get("id"),
                        event.get("underlying"),
                        event.get("premium_usd", 0),
                        event.get("classification"),
                        len(matches),
                    )
                    await fan_out.dispatch(matches, filters_by_id)
                else:
                    log.debug(
                        "no-match  id=%s  ticker=%s  prem=$%.0f  cls=%s",
                        event.get("id"),
                        event.get("underlying"),
                        event.get("premium_usd", 0),
                        event.get("classification"),
                    )
            except Exception as exc:
                log.error("delivery failed for id=%s: %s", event.get("id"), exc)
    finally:
        await consumer.stop()


def main() -> None:
    cfg = DeliveryConfig.from_env()

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    main_task = loop.create_task(run(cfg))

    def _shutdown(sig, _frame):
        log.info("delivery: received %s — shutting down", sig.name)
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
