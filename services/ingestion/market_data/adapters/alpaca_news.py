"""
Alpaca News API adapter — real-time financial news headlines.

Same free Alpaca account as the equity quote adapter (ALPACA_API_KEY +
ALPACA_SECRET_KEY). No additional signup needed.

Free tier: unlimited news access via REST; WebSocket streaming on free tier.
Coverage: Benzinga, Dow Jones, MT Newswires, Globe Newswire, others.

Used for: narrative enrichment — correlating unusual flow with news events.
Example: "Large dark pool print in AAPL + news headline about supply chain
deal published 3 minutes earlier = possibly news-driven institutional flow."

The news adapter feeds the enrichment service, not the ingestion pipeline.
Alerts should only reference confirmed classified events (B-AI-3) — never
generate a narrative from a news headline alone.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import AsyncIterator

import aiohttp

from ..models import NewsItem

log = logging.getLogger(__name__)

_ALPACA_NEWS_BASE = "https://data.alpaca.markets/v1beta1/news"


class AlpacaNewsAdapter:
    """
    Alpaca Markets news API adapter.
    Uses the same API key/secret as the equity quote adapter.
    """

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

    async def news_stream(self) -> AsyncIterator[NewsItem]:
        """
        Poll recent financial news headlines.
        Yields NewsItem objects for the most recent 50 articles.
        In production, replace with WebSocket streaming.
        """
        async with aiohttp.ClientSession() as session:
            params = {"limit": 50, "sort": "DESC"}
            async with session.get(
                _ALPACA_NEWS_BASE, headers=self._headers, params=params
            ) as resp:
                if resp.status != 200:
                    log.warning("alpaca_news: fetch failed (status %s)", resp.status)
                    return
                data = await resp.json()

        for article in data.get("news", []):
            try:
                published_raw = article.get("created_at") or article.get("updated_at") or ""
                published_at = (
                    datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
                    if published_raw
                    else datetime.now(timezone.utc)
                )
                yield NewsItem(
                    headline=article.get("headline", ""),
                    tickers=[s.upper() for s in (article.get("symbols") or [])],
                    source=article.get("source", "unknown"),
                    url=article.get("url", ""),
                    published_at=published_at,
                    sentiment=article.get("sentiment", "unknown"),
                )
            except Exception as exc:
                log.debug("alpaca_news: skipping malformed article: %s", exc)
                continue
