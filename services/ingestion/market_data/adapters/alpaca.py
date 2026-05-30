"""
Alpaca Markets free-tier adapter.

Free account at alpaca.markets (no credit card).
Used as an equity quote fallback when Polygon.io is unavailable.

Capability:
  - US equity real-time quotes via IEX: yes
  - US equity SIP quotes (15-min delay): yes
  - WebSocket streaming (equity): yes
  - Options data: limited on free tier — not used here
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

import aiohttp

log = logging.getLogger(__name__)

_ALPACA_DATA_BASE = os.environ.get("ALPACA_BASE_URL", "https://data.alpaca.markets")


class AlpacaFreeAdapter:
    """Alpaca free-tier equity quote adapter. Fallback for equity spot prices."""

    def __init__(self) -> None:
        key = os.environ.get("ALPACA_API_KEY", "").strip()
        secret = os.environ.get("ALPACA_SECRET_KEY", "").strip()
        if not key or not secret:
            raise RuntimeError(
                "ALPACA_API_KEY and ALPACA_SECRET_KEY are not set. "
                "Get a free account at https://alpaca.markets"
            )
        self._headers = {
            "APCA-API-KEY-ID": key,
            "APCA-API-SECRET-KEY": secret,
        }

    async def last_trade(self, symbol: str) -> float:
        """Return the last trade price for symbol, or 0.0 on failure."""
        url = f"{_ALPACA_DATA_BASE}/v2/stocks/{symbol}/trades/latest"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self._headers) as resp:
                if resp.status != 200:
                    log.warning("alpaca: last_trade failed for %s (status %s)", symbol, resp.status)
                    return 0.0
                data = await resp.json()
        return float(data.get("trade", {}).get("p", 0.0))
