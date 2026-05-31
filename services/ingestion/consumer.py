"""
IngestionConsumer — drives the two ingestion loops concurrently:

  options loop  — polls option chains every INGEST_POLL_INTERVAL seconds,
                  diffs volume against the previous snapshot, emits RawEvents
                  to Redpanda topic flow.raw for the Rust classifier (S1.3).

  dark pool loop — streams DarkPoolPrints from the provider (IBKR TWS when
                   available, replay simulation otherwise) and emits them to
                   flow.darkpool for enrichment context.

Both loops run inside a single asyncio.gather() and are cancelled cleanly
on SIGINT/SIGTERM via main.py.
"""

from __future__ import annotations

import asyncio
import logging

from .config import IngestConfig
from .producer import RawEventProducer
from .transform import chain_to_raw_events, darkpool_print_to_event

log = logging.getLogger(__name__)


class IngestionConsumer:
    def __init__(self, config: IngestConfig) -> None:
        self._config = config
        self._options_producer = RawEventProducer(config.brokers, config.raw_topic)
        self._darkpool_producer = RawEventProducer(config.brokers, config.darkpool_topic)
        self._prev_volume: dict[str, int] = {}
        self._provider = None

    async def start(self) -> None:
        from .market_data.registry import get_provider

        self._provider = get_provider()
        await self._options_producer.start()
        await self._darkpool_producer.start()
        log.info(
            "ingestion started  vendor=%s  realtime=%s  watchlist=%s",
            self._provider.vendor_name,
            self._provider.is_realtime,
            self._config.watchlist,
        )

    async def stop(self) -> None:
        await self._options_producer.stop()
        await self._darkpool_producer.stop()

    async def run(self) -> None:
        await asyncio.gather(
            self._options_loop(),
            self._darkpool_loop(),
        )

    # ── Options loop ──────────────────────────────────────────────────────────

    async def _options_loop(self) -> None:
        first = True
        while True:
            for ticker in self._config.watchlist:
                try:
                    await self._poll_ticker(ticker, seed_only=first)
                except Exception as exc:
                    log.error("poll_ticker(%s) error: %s", ticker, exc)
            first = False
            await asyncio.sleep(self._config.poll_interval)

    async def _poll_ticker(self, ticker: str, *, seed_only: bool) -> None:
        chain = await self._provider.option_chain(ticker)

        events = chain_to_raw_events(
            chain,
            self._prev_volume,
            min_premium_usd=self._config.min_premium_usd,
            seed_only=seed_only,
        )

        for quote in chain.quotes:
            key = f"{ticker}:{quote.expiry}:{quote.strike}:{quote.right.value}"
            self._prev_volume[key] = quote.volume

        if seed_only:
            log.debug("seeded cache  ticker=%s  strikes=%d", ticker, len(chain.quotes))
            return

        for event in events:
            await self._options_producer.send(event)

        if events:
            log.info("ticker=%-6s  emitted=%d  raw events", ticker, len(events))

    # ── Dark pool loop ─────────────────────────────────────────────────────────

    async def _darkpool_loop(self) -> None:
        async for print_ in self._provider.dark_pool_stream():
            try:
                event = darkpool_print_to_event(print_)
                await self._darkpool_producer.send(event)
                log.debug(
                    "darkpool  ticker=%-6s  size=%d  simulated=%s",
                    print_.underlying,
                    print_.size,
                    print_.is_simulated,
                )
            except Exception as exc:
                log.error("darkpool send error: %s", exc)
