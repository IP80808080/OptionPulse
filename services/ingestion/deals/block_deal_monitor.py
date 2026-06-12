"""
BlockDealMonitor — real-time NSE block-deal window capture (08:45-09:00 IST).

Polls the NSE block-deal feed every minute *only* during the pre-open block
window, deduplicates each print by a stable hash, and emits BLOCK_DEAL
(tier_min=0 — the founder gets it immediately; paid tiers get it 15-min delayed
via P3 delivery) when notional clears 5× the symbol's 5-day average.

The network fetch is isolated in ``_fetch_block_deals`` (overridable / mockable)
so the window logic, dedup, and threshold stay unit-testable with zero I/O —
matching the NSEDataHub pattern.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, time

from . import DealStream, _now_ist

log = logging.getLogger(__name__)

_BLOCK_NOTIONAL_MULTIPLIER = 5.0


class BlockDealMonitor(DealStream):
    """Captures NSE block deals during the 08:45-09:00 IST pre-open window."""

    SOURCE = "NSE_BLOCK"

    BLOCK_WINDOW_START = time(8, 45)
    BLOCK_WINDOW_END = time(9, 0)
    NSE_BLOCK_DEAL_URL = "https://www.nseindia.com/api/block-deal"
    POLL_INTERVAL_SECONDS = 60

    def __init__(
        self,
        nse_adapter: object = None,
        ch_client: object = None,
        kafka_producer: object = None,
        valkey_client: object = None,
    ) -> None:
        super().__init__(ch_client, kafka_producer)
        self._nse = nse_adapter
        self._valkey = valkey_client
        self._seen: set[str] = set()

    # ── Window ───────────────────────────────────────────────────────────────

    def is_in_block_window(self, now: datetime | None = None) -> bool:
        now = now or _now_ist()
        if now.weekday() >= 5:  # weekend
            return False
        return self.BLOCK_WINDOW_START <= now.time() <= self.BLOCK_WINDOW_END

    # ── Poll ─────────────────────────────────────────────────────────────────

    async def poll_block_deals(self, now: datetime | None = None) -> None:
        """Poll the block-deal feed — no-op outside the 08:45-09:00 IST window."""
        if not self.is_in_block_window(now):
            return
        raw = await self._fetch_block_deals()
        for deal in self.parse_block_deals(raw):
            self.process_deal(deal)

    async def _fetch_block_deals(self) -> dict:
        """Fetch raw block deals from the NSE feed. Network-isolated for tests."""
        if self._nse is None:
            return {}
        try:
            return await self._nse.block_deals()  # type: ignore[union-attr]
        except Exception as exc:
            log.error("block-deal fetch failed: %s", exc)
            return {}

    @staticmethod
    def parse_block_deals(raw: dict) -> list[dict]:
        """Parse the NSE block-deal payload into deal dicts with computed notional."""
        deals: list[dict] = []
        for row in (raw or {}).get("data", []):
            if not isinstance(row, dict):
                continue
            symbol = str(row.get("symbol", row.get("Symbol", ""))).strip().upper()
            quantity = int(float(row.get("quantity", row.get("qty", 0)) or 0))
            price = float(row.get("price", row.get("tradePrice", 0)) or 0)
            if not symbol or quantity <= 0 or price <= 0:
                continue
            deals.append(
                {
                    "symbol": symbol,
                    "quantity": quantity,
                    "price": price,
                    "client_name": row.get("client", row.get("clientName", "")),
                    "deal_type": row.get("buySell", row.get("dealType", "")),
                    "timestamp": row.get("timestamp", row.get("date", "")),
                    "notional_inr": quantity * price,
                }
            )
        return deals

    # ── Dedup ────────────────────────────────────────────────────────────────

    @staticmethod
    def deal_id(deal: dict) -> str:
        raw = f"{deal['symbol']}:{deal['quantity']}:{deal['price']}:{deal.get('timestamp', '')}"
        return hashlib.md5(raw.encode()).hexdigest()

    def _is_dup(self, deal_id: str) -> bool:
        if deal_id in self._seen:
            return True
        if self._valkey is not None:
            try:
                if self._valkey.get(f"block_deal:seen:{deal_id}"):  # type: ignore[union-attr]
                    return True
            except Exception:
                pass
        return False

    def _mark_seen(self, deal_id: str) -> None:
        self._seen.add(deal_id)
        if self._valkey is not None:
            try:
                self._valkey.setex(f"block_deal:seen:{deal_id}", 86400, "1")  # type: ignore[union-attr]
            except Exception as exc:
                log.warning("Valkey setex block_deal:seen failed: %s", exc)

    # ── Process ──────────────────────────────────────────────────────────────

    def process_deal(self, deal: dict) -> None:
        """Dedup, threshold on 5× daily-avg notional, and emit BLOCK_DEAL."""
        deal_id = self.deal_id(deal)
        if self._is_dup(deal_id):
            return
        self._mark_seen(deal_id)

        notional = deal["notional_inr"]
        self._store_alt_data(self.SOURCE, notional, deal)

        avg = deal.get("avg_daily_notional") or self._avg_daily_notional(deal["symbol"])
        if not avg or avg <= 0:
            return
        ratio = notional / avg
        if ratio < _BLOCK_NOTIONAL_MULTIPLIER:
            return

        confidence = min(100.0, ratio / _BLOCK_NOTIONAL_MULTIPLIER * 65.0)
        narrative = (
            f"Block deal {deal['symbol']}: {deal['quantity']:,} shares "
            f"@ ₹{deal['price']:.1f}. Notional ₹{notional / 1e7:.1f}Cr. "
            f"{ratio:.1f}× 5-day avg."
        )
        self._emit(
            "BLOCK_DEAL",
            deal["symbol"],
            confidence,
            tier_min=0,
            notional_inr=notional,
            narrative=narrative,
        )
