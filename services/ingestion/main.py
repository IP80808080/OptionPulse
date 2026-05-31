"""
Entry point for the OptionPulse ingestion service.

Usage:
    python -m services.ingestion.main

Key environment variables:
    REDPANDA_BROKERS        bootstrap servers  (default: localhost:9092)
    WATCHLIST               comma-separated tickers  (default: SPY,QQQ,AAPL,MSFT,NVDA)
    DATA_VENDOR             provider  (default: free_stack)
    INGEST_POLL_INTERVAL    seconds between chain polls  (default: 60)
    INGEST_MIN_PREMIUM_USD  minimum notional to emit  (default: 50000)

The producer falls back to dry-run mode when aiokafka is not installed or
Redpanda is not reachable, so the options loop can be exercised locally
without the full stack running.
"""

from __future__ import annotations

import asyncio
import logging
import signal

from .config import IngestConfig
from .consumer import IngestionConsumer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger(__name__)


async def _run() -> None:
    config = IngestConfig.from_env()
    consumer = IngestionConsumer(config)
    await consumer.start()

    loop = asyncio.get_running_loop()
    stop = asyncio.Event()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)

    run_task = asyncio.create_task(consumer.run())
    await stop.wait()

    log.info("shutdown signal received")
    run_task.cancel()
    try:
        await run_task
    except asyncio.CancelledError:
        pass
    await consumer.stop()
    log.info("ingestion stopped cleanly")


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
