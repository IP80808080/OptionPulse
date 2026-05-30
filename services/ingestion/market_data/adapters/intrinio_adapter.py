"""
Intrinio provider stub — activated when DATA_VENDOR=intrinio.

Intrinio provides US equity and options data including dark pool signals.
Free sandbox: 500 calls/day (insufficient for ingestion dev, hence not
used in the free stack — but named as a production target).

Signup: https://intrinio.com
Sandbox: free, 500 calls/day.
Production: subscription pricing.

Implementation: P1 ingestion step (S1.2).
"""

from __future__ import annotations

import logging
import os
from typing import AsyncIterator

from ..base import MarketDataProvider
from ..models import (
    DarkPoolPrint,
    EarningsEvent,
    Form4Filing,
    OptionChain,
)
from .sec_edgar import SECEdgarAdapter
from .alpha_vantage import AlphaVantageAdapter
from ..free_stack import _compute_iv_percentile

log = logging.getLogger(__name__)


class IntrinioProvider(MarketDataProvider):
    """
    Intrinio market data provider stub.
    Activated by DATA_VENDOR=intrinio. Requires INTRINIO_API_KEY.
    Implementation: P1 ingestion step (S1.2).
    """

    vendor_name = "intrinio"
    is_realtime = True
    data_delay_seconds = 0

    def __init__(self) -> None:
        key = os.environ.get("INTRINIO_API_KEY", "").strip()
        if not key:
            raise RuntimeError(
                "INTRINIO_API_KEY is not set. "
                "Get a sandbox key at https://intrinio.com"
            )
        self._key = key
        log.info("intrinio: provider initialised (implementation pending P1/S1.2)")

    async def option_chain(self, underlying: str) -> OptionChain:
        raise NotImplementedError("IntrinioProvider.option_chain: implement in P1 (S1.2).")

    async def dark_pool_stream(self) -> AsyncIterator[DarkPoolPrint]:
        raise NotImplementedError("IntrinioProvider.dark_pool_stream: implement in P1 (S1.2).")
        yield  # type: ignore[misc]

    async def form4_stream(self) -> AsyncIterator[Form4Filing]:
        async for f in SECEdgarAdapter().form4_stream():
            yield f

    async def earnings_calendar(self, lookahead_days: int = 7) -> list[EarningsEvent]:
        return await AlphaVantageAdapter().earnings_calendar(lookahead_days)

    async def iv_percentile(self, underlying: str) -> float | None:
        chain = await self.option_chain(underlying)
        return _compute_iv_percentile(chain)
