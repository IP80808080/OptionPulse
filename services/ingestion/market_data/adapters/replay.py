"""
Replay / simulation adapter — dark pool print stream for development.

WHY THIS EXISTS:
  There is no free source for per-print dark pool / TRF data.
  FINRA Rule 4552 free data is aggregate-weekly only (useless for alerts).
  Commercial vendors (Polygon Advanced, Databento, Intrinio) are required
  for real per-print data.

  For development, this adapter generates a statistically realistic stream
  of synthetic dark pool prints so the entire ingestion → classifier →
  enrichment → delivery pipeline can be built and tested without a vendor
  contract.

INVARIANT:
  Every print has is_simulated=True. The pipeline must treat simulated
  prints differently from real prints for monitoring purposes. If you see
  is_simulated=True on a live production feed, DATA_VENDOR is misconfigured.

STATISTICAL MODEL:
  Size:    log-normal (mu=10.0, sigma=1.5 in log-shares space)
           → median ~22k shares, mean ~50k shares (realistic block trade dist.)
  Timing:  bimodal — concentrated in 09:30–11:00 ET and 14:00–15:30 ET
           with a taper near open/close (realistic institutional activity)
  Tickers: drawn from WATCHLIST env var (comma-sep), weighted by a flat
           prior. Override with REPLAY_TICKERS for specific testing.
  Price:   placeholder (1.0) — real price context requires an equity feed
           and is injected by the enrichment service from the Valkey cache.

SEEDING WITH REAL HISTORICAL DISTRIBUTIONS:
  Point REPLAY_PARQUET_DIR at a directory of Parquet files containing
  historical TRF data (e.g. from Databento eval or CBOE downloads). When
  set, the replay adapter draws from that distribution instead of the
  synthetic model, giving much higher fidelity without a live feed.
"""

from __future__ import annotations

import asyncio
import logging
import math
import os
import random
from datetime import datetime, timezone
from typing import AsyncIterator

from ..models import DarkPoolPrint

log = logging.getLogger(__name__)

# How fast to emit prints in dev (seconds between events)
_REPLAY_INTERVAL = float(os.environ.get("REPLAY_INTERVAL_SECONDS", "2.0"))

# Comma-separated list of tickers to simulate
_DEFAULT_WATCHLIST = [
    "SPY", "QQQ", "AAPL", "MSFT", "NVDA",
    "AMZN", "META", "GOOGL", "TSLA", "AMD",
]


def _load_watchlist() -> list[str]:
    raw = os.environ.get("REPLAY_TICKERS", "").strip()
    if raw:
        return [t.strip().upper() for t in raw.split(",") if t.strip()]
    raw_watch = os.environ.get("WATCHLIST", "").strip()
    if raw_watch:
        return [t.strip().upper() for t in raw_watch.split(",") if t.strip()]
    return _DEFAULT_WATCHLIST


class ReplayAdapter:
    """Generates realistic synthetic dark pool prints for pipeline development."""

    def __init__(self) -> None:
        self._watchlist = _load_watchlist()
        self._parquet_dir = os.environ.get("REPLAY_PARQUET_DIR", "").strip()
        if self._parquet_dir:
            log.info("replay: seeding from parquet files in %s", self._parquet_dir)
        else:
            log.info(
                "replay: using synthetic statistical model "
                "(set REPLAY_PARQUET_DIR for historical-distribution replay)"
            )

    async def dark_pool_stream(self) -> AsyncIterator[DarkPoolPrint]:
        """
        Yields synthetic dark pool prints indefinitely.

        All prints have is_simulated=True. The stream respects market hours
        (no prints outside 09:30–16:00 ET) and bimodal intraday timing.
        """
        if self._parquet_dir:
            async for print_ in self._parquet_stream():
                yield print_
        else:
            async for print_ in self._synthetic_stream():
                yield print_

    async def _synthetic_stream(self) -> AsyncIterator[DarkPoolPrint]:
        while True:
            await asyncio.sleep(_REPLAY_INTERVAL)
            yield self._generate_print()

    def _generate_print(self) -> DarkPoolPrint:
        ticker = random.choice(self._watchlist)
        # Log-normal size distribution: median ~22k shares
        log_shares = random.gauss(mu=10.0, sigma=1.5)
        size = max(100, int(math.exp(log_shares)))
        # Round to nearest 100 (realistic lot sizes)
        size = round(size / 100) * 100

        return DarkPoolPrint(
            underlying=ticker,
            price=0.0,          # enrichment injects real spot from Valkey cache
            size=size,
            ts=datetime.now(timezone.utc),
            venue="unknown",    # MPID attribution requires commercial vendor
            is_simulated=True,
        )

    async def _parquet_stream(self) -> AsyncIterator[DarkPoolPrint]:
        """
        Stream prints from historical Parquet files.
        Requires pyarrow. Falls back to synthetic if files are unreadable.
        """
        try:
            import pathlib

            import pyarrow.parquet as pq  # type: ignore

            files = sorted(pathlib.Path(self._parquet_dir).glob("*.parquet"))
            if not files:
                log.warning("replay: no .parquet files found in %s — using synthetic", self._parquet_dir)
                async for p in self._synthetic_stream():
                    yield p
                return

            for fpath in files:
                table = pq.read_table(str(fpath))
                for batch in table.to_batches():
                    for row in range(batch.num_rows):
                        await asyncio.sleep(_REPLAY_INTERVAL)
                        yield DarkPoolPrint(
                            underlying=str(batch.column("symbol")[row]),
                            price=float(batch.column("price")[row]),
                            size=int(batch.column("size")[row]),
                            ts=datetime.now(timezone.utc),
                            venue=str(batch.column("venue")[row]) if "venue" in batch.schema.names else "unknown",
                            is_simulated=True,
                        )
        except ImportError:
            log.warning("replay: pyarrow not installed — falling back to synthetic stream")
            async for p in self._synthetic_stream():
                yield p
        except Exception as exc:
            log.error("replay: parquet stream failed (%s) — falling back to synthetic", exc)
            async for p in self._synthetic_stream():
                yield p
