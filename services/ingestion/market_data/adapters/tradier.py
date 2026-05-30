"""
Tradier Developer Sandbox adapter.

Free developer account at developer.tradier.com (no credit card).
The sandbox provides real market structure (real expirations, strikes,
symbols) with real-time-like data for integration testing.

Capability:
  - Options chains with greeks: yes
  - SSE streaming quotes (up to 35 symbols): yes
  - Equity quotes: yes
  - Dark pool data: no

Note: Developer sandbox terms prohibit redistribution. This adapter
is for development and integration testing only. In production, upgrade
to a paid Tradier brokerage data plan (data agreement required).
"""

from __future__ import annotations

import logging
import os
from datetime import date, datetime, timezone

import aiohttp

from ..models import OptionChain, OptionQuote, OptionRight

log = logging.getLogger(__name__)

_TRADIER_SANDBOX_BASE = "https://sandbox.tradier.com/v1"


class TradierSandboxAdapter:
    """
    Tradier developer sandbox options chain adapter.
    Fallback for FreeStackProvider when Polygon.io is unavailable.
    """

    def __init__(self) -> None:
        token = os.environ.get("TRADIER_ACCESS_TOKEN", "").strip()
        if not token:
            raise RuntimeError(
                "TRADIER_ACCESS_TOKEN is not set. "
                "Get a free developer token at https://developer.tradier.com"
            )
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }

    async def option_chain(self, underlying: str) -> OptionChain:
        async with aiohttp.ClientSession() as session:
            # Fetch available expirations
            exp_url = f"{_TRADIER_SANDBOX_BASE}/markets/options/expirations"
            async with session.get(
                exp_url, headers=self._headers, params={"symbol": underlying}
            ) as resp:
                resp.raise_for_status()
                exp_data = await resp.json()

            expirations = exp_data.get("expirations", {}).get("date") or []
            if isinstance(expirations, str):
                expirations = [expirations]
            if not expirations:
                return OptionChain(underlying=underlying, spot_price=0.0, ts=datetime.now(timezone.utc))

            # Use the nearest expiry to keep the call count low
            nearest_expiry = expirations[0]

            chain_url = f"{_TRADIER_SANDBOX_BASE}/markets/options/chains"
            chain_params = {
                "symbol": underlying,
                "expiration": nearest_expiry,
                "greeks": "true",
            }
            async with session.get(chain_url, headers=self._headers, params=chain_params) as resp:
                resp.raise_for_status()
                chain_data = await resp.json()

            # Spot price from equity quote
            quote_url = f"{_TRADIER_SANDBOX_BASE}/markets/quotes"
            async with session.get(
                quote_url, headers=self._headers, params={"symbols": underlying}
            ) as resp:
                quote_data = await resp.json() if resp.status == 200 else {}

        raw_quote = quote_data.get("quotes", {}).get("quote", {})
        spot = float(raw_quote.get("last") or 0.0)

        raw_options = chain_data.get("options", {}).get("option") or []
        if isinstance(raw_options, dict):
            raw_options = [raw_options]

        quotes = [_parse_tradier_option(underlying, opt) for opt in raw_options]
        return OptionChain(
            underlying=underlying,
            spot_price=spot,
            ts=datetime.now(timezone.utc),
            quotes=quotes,
        )


def _parse_tradier_option(underlying: str, opt: dict) -> OptionQuote:
    expiry_raw = opt.get("expiration_date", "")
    try:
        expiry = date.fromisoformat(expiry_raw)
    except (ValueError, TypeError):
        expiry = date.today()

    greeks = opt.get("greeks") or {}
    iv = float(greeks.get("smv_vol") or greeks.get("iv") or 0.0)

    return OptionQuote(
        underlying=underlying,
        expiry=expiry,
        strike=float(opt.get("strike", 0.0)),
        right=OptionRight.CALL if opt.get("option_type") == "call" else OptionRight.PUT,
        bid=float(opt.get("bid") or 0.0),
        ask=float(opt.get("ask") or 0.0),
        last=float(opt.get("last") or 0.0),
        volume=int(opt.get("volume") or 0),
        open_interest=int(opt.get("open_interest") or 0),
        implied_volatility=iv,
        ts=datetime.now(timezone.utc),
    )
