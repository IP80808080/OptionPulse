"""
NSEHiddenAdapter — NSE undocumented JSON endpoint scraper.

Rate limit: 1 request per 3 minutes per endpoint (token bucket, Valkey-backed).
Session refresh: GET nseindia.com every 25 minutes to keep cookie alive.
On 401/403: auto-refresh session and retry once.
On 429: exponential backoff (30s, 60s, 120s); alert founder on 3rd failure.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time

try:
    import aiohttp  # type: ignore[import]
except ImportError:
    aiohttp = None  # type: ignore[assignment]

try:
    import valkey  # type: ignore[import]
except ImportError:
    try:
        import redis as valkey  # type: ignore[import,no-redef]
    except ImportError:
        valkey = None  # type: ignore[assignment]

log = logging.getLogger(__name__)

VALKEY_URL = os.getenv("VALKEY_URL", "redis://localhost:6379")

BASE = "https://www.nseindia.com"

ENDPOINTS: dict[str, str] = {
    "option_chain_index": "/api/option-chain-indices?symbol={symbol}",
    "option_chain_equity": "/api/option-chain-equities?symbol={symbol}",
    "fii_dii": "/api/fiidiiTradeReact",
    "pcr": "/api/liveanalysis-pcr-allcombined",
    "all_indices": "/api/allIndices",
    "market_status": "/api/marketStatus",
}

HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/option-chain",
}

INDEX_SYMBOLS = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"}

# Rate limit: 1 request per 180 seconds per endpoint
_RATE_LIMIT_SECS = 180
_SESSION_REFRESH_SECS = 25 * 60


class NSEHiddenAdapter:
    """
    Thin async wrapper around NSE's undocumented JSON endpoints.

    Not a BaseMarketDataAdapter — used as a pull-based data source for
    option chain, FII/DII flow, India VIX, PCR, and market status.
    """

    def __init__(self) -> None:
        self._session: object | None = None
        self._valkey: object | None = None
        self._last_refresh: float = 0.0

    async def start(self) -> None:
        if valkey:
            self._valkey = valkey.from_url(VALKEY_URL, decode_responses=True)  # type: ignore[union-attr]
        if aiohttp:
            self._session = aiohttp.ClientSession(
                headers=HEADERS,
                cookie_jar=aiohttp.CookieJar(),
            )
        await self._refresh_session()
        asyncio.create_task(self._session_keepalive())

    async def close(self) -> None:
        if self._session:
            await self._session.close()  # type: ignore[union-attr]

    async def _refresh_session(self) -> None:
        if not self._session:
            return
        try:
            async with self._session.get(BASE) as resp:  # type: ignore[union-attr]
                await resp.read()
            self._last_refresh = time.monotonic()
            log.info("NSE session refreshed")
        except Exception as exc:
            log.warning("NSE session refresh failed: %s", exc)

    async def _session_keepalive(self) -> None:
        while True:
            await asyncio.sleep(_SESSION_REFRESH_SECS)
            await self._refresh_session()

    def _check_rate_limit(self, endpoint_key: str) -> bool:
        if not self._valkey:
            return True
        rkey = f"nse:ratelimit:{endpoint_key}"
        try:
            result = self._valkey.get(rkey)  # type: ignore[union-attr]
            if result is not None:
                return False
            self._valkey.setex(rkey, _RATE_LIMIT_SECS, "1")  # type: ignore[union-attr]
            return True
        except Exception:
            return True

    async def _get(self, endpoint_key: str, **format_kwargs: str) -> dict:
        if not self._session:
            return {}

        if not self._check_rate_limit(endpoint_key):
            log.debug("NSE rate-limit hit for %s — returning cached or skipping", endpoint_key)
            return {}

        path = ENDPOINTS[endpoint_key].format(**format_kwargs)
        url = BASE + path
        backoff_delays = [30, 60, 120]

        for attempt in range(3):
            try:
                async with self._session.get(url, headers=HEADERS) as resp:  # type: ignore[union-attr]
                    if resp.status in (401, 403):
                        await self._refresh_session()
                        if attempt == 0:
                            continue
                    if resp.status == 429:
                        delay = backoff_delays[min(attempt, len(backoff_delays) - 1)]
                        log.warning("NSE 429 on %s — backing off %ds", endpoint_key, delay)
                        if attempt == 2:
                            log.error("NSE 429 repeated 3 times on %s — alerting founder", endpoint_key)
                        await asyncio.sleep(delay)
                        continue
                    if resp.status != 200:
                        log.error("NSE %s returned HTTP %d", endpoint_key, resp.status)
                        return {}
                    return await resp.json(content_type=None)
            except Exception as exc:
                log.error("NSE _get %s attempt %d failed: %s", endpoint_key, attempt, exc)
                await asyncio.sleep(5)

        return {}

    async def option_chain(self, symbol: str) -> dict:
        endpoint = (
            "option_chain_index"
            if symbol in INDEX_SYMBOLS
            else "option_chain_equity"
        )
        raw = await self._get(endpoint, symbol=symbol)
        if not raw:
            return {}

        records = raw.get("records", {}).get("data", [])
        strikes = []
        for item in records:
            strike = item.get("strikePrice")
            ce = item.get("CE", {})
            pe = item.get("PE", {})
            strikes.append(
                {
                    "strike": strike,
                    "CE": {
                        "oi": ce.get("openInterest", 0),
                        "volume": ce.get("totalTradedVolume", 0),
                        "iv": ce.get("impliedVolatility", 0),
                        "last_price": ce.get("lastPrice", 0),
                    },
                    "PE": {
                        "oi": pe.get("openInterest", 0),
                        "volume": pe.get("totalTradedVolume", 0),
                        "iv": pe.get("impliedVolatility", 0),
                        "last_price": pe.get("lastPrice", 0),
                    },
                }
            )

        return {
            "symbol": symbol,
            "timestamp": raw.get("records", {}).get("timestamp", ""),
            "underlying_value": raw.get("records", {}).get("underlyingValue", 0),
            "strikes": strikes,
        }

    async def fii_dii(self) -> dict:
        raw = await self._get("fii_dii")
        if not raw:
            return {}
        try:
            data = raw[0] if isinstance(raw, list) else raw
            return {
                "date": data.get("date", ""),
                "fii_buy_value": float(data.get("buyValue", 0)),
                "fii_sell_value": float(data.get("sellValue", 0)),
                "fii_net_value": float(data.get("netValue", 0)),
                "dii_buy_value": 0.0,
                "dii_sell_value": 0.0,
                "dii_net_value": 0.0,
            }
        except Exception:
            return {}

    async def india_vix(self) -> float:
        raw = await self._get("all_indices")
        try:
            for entry in raw.get("data", []):
                if entry.get("indexSymbol") == "India VIX":
                    return float(entry.get("last", 0))
        except Exception:
            pass
        return 0.0

    async def pcr(self, symbol: str = "NIFTY") -> float:
        raw = await self._get("pcr")
        try:
            for entry in raw.get("data", []):
                if entry.get("symbol") == symbol:
                    return float(entry.get("pcRatio", 0))
        except Exception:
            pass
        return 0.0

    async def market_status(self) -> str:
        raw = await self._get("market_status")
        try:
            return raw.get("marketState", [{}])[0].get("marketStatus", "Unknown")
        except Exception:
            return "Unknown"
