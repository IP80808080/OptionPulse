"""
Congressional trade disclosure adapter.

US law (STOCK Act, 2012) requires Senators and House members to disclose
personal stock trades within 45 days of the transaction. Disclosures are
public record.

Free sources:
  1. Quiver Quantitative free API tier — aggregates House + Senate disclosures
     https://api.quiverquant.com (free tier, 100 calls/day)
  2. House Clerk direct (clerk.house.gov) — raw PDFs, harder to parse
  3. Senate eFD (efts.senate.gov) — raw XML/PDF

Why this matters for OptionPulse:
  Politician trades + dark pool prints + unusual options in the same ticker
  within the same session = strong pre-information signal. Not insider trading
  by definition (politicians are exempt from insider trading laws on non-public
  govt info under certain conditions) but statistically significant.

Rate limit: 100 calls/day on Quiver free tier.
Cache with 12h TTL in Valkey — disclosures are published sporadically.
"""

from __future__ import annotations

import logging
import os
from datetime import date, datetime, timedelta, timezone

import aiohttp

from ..models import CongressionalTrade

log = logging.getLogger(__name__)

_QUIVER_BASE = "https://api.quiverquant.com/beta"


class CongressionalAdapter:
    """
    Congressional trade disclosure adapter via Quiver Quantitative free tier.
    Free: 100 calls/day. Cache aggressively — disclosures are infrequent.
    """

    def __init__(self) -> None:
        key = os.environ.get("QUIVER_API_KEY", "").strip()
        if not key:
            raise RuntimeError(
                "QUIVER_API_KEY is not set. "
                "Get a free key at https://api.quiverquant.com (free tier, no credit card)."
            )
        self._headers = {"Authorization": f"Token {key}"}

    async def congressional_trades(self, lookahead_days: int = 30) -> list[CongressionalTrade]:
        """
        Fetch recent congressional stock trades from Quiver Quantitative.
        Returns trades disclosed within the last lookahead_days.
        """
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{_QUIVER_BASE}/live/congresstrading",
                headers=self._headers,
            ) as resp:
                if resp.status != 200:
                    log.warning("congressional: fetch failed (status %s)", resp.status)
                    return []
                data = await resp.json()

        cutoff = date.today() - timedelta(days=lookahead_days)
        trades: list[CongressionalTrade] = []

        for item in (data if isinstance(data, list) else []):
            try:
                disc_date_raw = item.get("Date") or item.get("ReportDate") or ""
                disc_date = date.fromisoformat(disc_date_raw[:10]) if disc_date_raw else date.today()
                if disc_date < cutoff:
                    continue

                txn_raw = item.get("TransactionDate") or disc_date_raw
                txn_date = date.fromisoformat(txn_raw[:10]) if txn_raw else disc_date

                trades.append(
                    CongressionalTrade(
                        member_name=item.get("Representative") or item.get("Senator") or "Unknown",
                        chamber="house" if "Representative" in item else "senate",
                        ticker=(item.get("Ticker") or "").upper(),
                        transaction_type=(item.get("Transaction") or "unknown").lower(),
                        amount_range=item.get("Range") or item.get("Amount") or "unknown",
                        transaction_date=txn_date,
                        disclosure_date=disc_date,
                    )
                )
            except Exception as exc:
                log.debug("congressional: skipping malformed record: %s", exc)
                continue

        return trades
