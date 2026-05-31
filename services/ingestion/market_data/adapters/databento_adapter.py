"""
Databento provider stub — activated when DATA_VENDOR=databento.

Databento provides real-time and historical US equities + options data
including per-print TRF / dark pool data with MPID attribution.

Signup: https://databento.com
Pricing: pay-per-GB for historical; subscription for live feeds.
Historical eval: free for small pulls (useful for seeding REPLAY_PARQUET_DIR).

This stub is a placeholder. Full implementation is a P1 ingestion task
(S1.2 — Ingestion skeleton). The interface contract is defined here so
registry.py can import it without error in all environments.
"""

from __future__ import annotations

import logging
import os
from typing import AsyncIterator

from ..base import MarketDataProvider
from ..free_stack import _compute_iv_percentile
from ..models import (
    DarkPoolPrint,
    EarningsEvent,
    Form4Filing,
    OptionChain,
)
from .alpha_vantage import AlphaVantageAdapter
from .sec_edgar import SECEdgarAdapter

log = logging.getLogger(__name__)


class DatabentoProvider(MarketDataProvider):
    """
    Databento real-time market data provider.

    Activated by DATA_VENDOR=databento. Requires DATABENTO_API_KEY.
    Full MBO/MBP options + real per-print TRF dark pool data.

    Implementation: P1 ingestion step (S1.2).
    """

    vendor_name = "databento"
    is_realtime = True
    data_delay_seconds = 0

    def __init__(self) -> None:
        key = os.environ.get("DATABENTO_API_KEY", "").strip()
        if not key:
            raise RuntimeError(
                "DATABENTO_API_KEY is not set. "
                "Set it from the Databento dashboard: https://databento.com"
            )
        self._key = key
        log.info("databento: provider initialised (implementation pending P1/S1.2)")

    async def option_chain(self, underlying: str) -> OptionChain:
        raise NotImplementedError(
            "DatabentoProvider.option_chain: implement in P1 (S1.2 ingestion skeleton). "
            "Use the databento Python SDK: client.timeseries.get_range() with schema='mbo'."
        )

    async def dark_pool_stream(self) -> AsyncIterator[DarkPoolPrint]:
        raise NotImplementedError(
            "DatabentoProvider.dark_pool_stream: implement in P1 (S1.2). "
            "Subscribe to XNAS.ITCH or OPRA.PILLAR feed with TRF schema."
        )
        # Unreachable but required for generator typing
        yield  # type: ignore[misc]

    async def form4_stream(self) -> AsyncIterator[Form4Filing]:
        async for f in SECEdgarAdapter().form4_stream():
            yield f

    async def earnings_calendar(self, lookahead_days: int = 7) -> list[EarningsEvent]:
        return await AlphaVantageAdapter().earnings_calendar(lookahead_days)

    async def iv_percentile(self, underlying: str) -> float | None:
        chain = await self.option_chain(underlying)
        return _compute_iv_percentile(chain)
