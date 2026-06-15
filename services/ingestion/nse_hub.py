"""
NSEDataHub — APScheduler orchestrator for every NSE/BSE pull-based data source.

One cron-coordinated hub schedules all eight pull jobs so no source is missed or
double-polled:

    option_chain         IntervalTrigger 180s    OptionChainScraper.poll_all_symbols
    fii_dii              */30 9-15 mon-fri        FII/DII net → FII_CAPITULATION / FII_ACCUMULATION
    india_vix            */15 9-15 mon-fri        India VIX → Valkey live:vix (classifier input)
    premarket_setup      07:45 mon-fri            stub, filled in P2.2
    bhavcopy_daily       18:30 mon-fri            BhavcopyCPipeline.run_daily
    bse_insider          17:00 mon-fri            BSE insider trades → INSIDER_BUY
    block_deals_preopen  */1 hour=8 mon-fri       block-deal window 08:45-09:00 → BLOCK_DEAL
    bulk_deals           17:30 mon-fri            NSE/BSE bulk deals → BULK_DEAL

Compliance: only DERIVED signals (FlowEvent dicts) leave the ingestion layer and
reach Redpanda ``flow.events`` (B-DATA-1). Raw market data never crosses out.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import date, datetime, time

try:
    from zoneinfo import ZoneInfo  # type: ignore[import]
except ImportError:
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore[import,no-redef]
    except ImportError:
        ZoneInfo = None  # type: ignore[assignment]

try:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler  # type: ignore[import]
    from apscheduler.triggers.cron import CronTrigger  # type: ignore[import]
    from apscheduler.triggers.interval import IntervalTrigger  # type: ignore[import]
except ImportError:  # pragma: no cover - apscheduler is a CI dependency
    AsyncIOScheduler = None  # type: ignore[assignment,misc]
    CronTrigger = None  # type: ignore[assignment,misc]
    IntervalTrigger = None  # type: ignore[assignment,misc]

log = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata") if ZoneInfo else None

INDEX_SYMBOLS = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"}

# Signal thresholds (crores INR for FII flow).
_FII_CAPITULATION_NET = -3000.0
_FII_ACCUMULATION_NET = 2000.0
_BLOCK_DEAL_NOTIONAL_MULTIPLIER = 5.0
_BULK_DEAL_PCT_OF_EQUITY = 0.5  # > 0.5% of outstanding shares

# Block-deal pre-open window.
_BLOCK_WINDOW_START = time(8, 45)
_BLOCK_WINDOW_END = time(9, 0)


def _now_ist() -> datetime:
    return datetime.now(IST) if IST else datetime.utcnow()


class NSEDataHub:
    """
    Schedules and runs all NSE/BSE pull-based data sources.

    Every collaborator is optional so the hub can be constructed in tests with
    mocks and in dry-run without a live broker / Redpanda / ClickHouse.
    """

    IST = IST

    def __init__(
        self,
        nse: object = None,
        option_chain_scraper: object = None,
        bhavcopy_pipeline: object = None,
        bse_scraper: object = None,
        ch_client: object = None,
        kafka_producer: object = None,
        valkey_client: object = None,
    ) -> None:
        self._nse = nse
        self._option_chain_scraper = option_chain_scraper
        self._bhavcopy_pipeline = bhavcopy_pipeline
        self._bse = bse_scraper
        self._ch = ch_client
        self._kafka = kafka_producer
        self._valkey = valkey_client
        self._scheduler: object | None = None

    # ── Scheduling ───────────────────────────────────────────────────────────

    def setup_jobs(self) -> object:
        """Register all eight pull jobs on an AsyncIOScheduler and return it."""
        if AsyncIOScheduler is None:
            raise RuntimeError("apscheduler not installed — cannot setup_jobs()")

        scheduler = AsyncIOScheduler(timezone=IST)

        scheduler.add_job(
            self._run_option_chain,
            trigger=IntervalTrigger(seconds=180),
            id="option_chain",
        )
        scheduler.add_job(
            self.poll_fii_dii,
            trigger=CronTrigger(minute="*/30", hour="9-15", day_of_week="mon-fri", timezone=IST),
            id="fii_dii",
        )
        scheduler.add_job(
            self.poll_india_vix,
            trigger=CronTrigger(minute="*/15", hour="9-15", day_of_week="mon-fri", timezone=IST),
            id="india_vix",
        )
        scheduler.add_job(
            self.run_premarket_setup,
            trigger=CronTrigger(hour=7, minute=45, day_of_week="mon-fri", timezone=IST),
            id="premarket_setup",
        )
        scheduler.add_job(
            self._run_bhavcopy,
            trigger=CronTrigger(hour=18, minute=30, day_of_week="mon-fri", timezone=IST),
            id="bhavcopy_daily",
        )
        scheduler.add_job(
            self.scrape_bse_insider_trades,
            trigger=CronTrigger(hour=17, minute=0, day_of_week="mon-fri", timezone=IST),
            id="bse_insider",
        )
        scheduler.add_job(
            self.poll_block_deals,
            trigger=CronTrigger(minute="*", hour="8", day_of_week="mon-fri", timezone=IST),
            id="block_deals_preopen",
        )
        scheduler.add_job(
            self.poll_bulk_deals,
            trigger=CronTrigger(hour=17, minute=30, day_of_week="mon-fri", timezone=IST),
            id="bulk_deals",
        )

        self._scheduler = scheduler
        return scheduler

    def start(self) -> None:
        if self._scheduler is None:
            self.setup_jobs()
        self._scheduler.start()  # type: ignore[union-attr]
        log.info("NSEDataHub started — 8 jobs scheduled (Asia/Kolkata)")

    def stop(self) -> None:
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=False)  # type: ignore[union-attr]

    # ── Jobs ─────────────────────────────────────────────────────────────────

    async def _run_option_chain(self) -> None:
        if self._option_chain_scraper is not None:
            await self._option_chain_scraper.poll_all_symbols()  # type: ignore[union-attr]

    async def _run_bhavcopy(self) -> None:
        if self._bhavcopy_pipeline is not None:
            await self._bhavcopy_pipeline.run_daily()  # type: ignore[union-attr]

    async def poll_fii_dii(self) -> None:
        """Poll FII/DII net flow; persist and emit capitulation/accumulation signals."""
        if self._nse is None:
            return
        data = await self._nse.fii_dii()  # type: ignore[union-attr]
        if not data:
            return

        net = float(data.get("fii_net_value", 0.0))
        self._store_fii_dii(data)
        if self._valkey is not None:
            try:
                self._valkey.setex("live:fii_net:today", 86400, net)  # type: ignore[union-attr]
            except Exception as exc:
                log.warning("Valkey set live:fii_net failed: %s", exc)

        if net < _FII_CAPITULATION_NET:
            self._emit(
                "FII_CAPITULATION",
                symbol="FII_FLOW",
                underlying_index="",
                confidence=90.0,
                tier_min=0,
                fii_net_today=net,
            )
        elif net > _FII_ACCUMULATION_NET and self._nifty_down():
            self._emit(
                "FII_ACCUMULATION",
                symbol="FII_FLOW",
                underlying_index="",
                confidence=75.0,
                tier_min=0,
                fii_net_today=net,
            )

    async def poll_india_vix(self) -> None:
        """Poll India VIX and cache it in Valkey for the classifier (live:vix)."""
        if self._nse is None:
            return
        vix = await self._nse.india_vix()  # type: ignore[union-attr]
        if vix and self._valkey is not None:
            try:
                self._valkey.setex("live:vix", 86400, float(vix))  # type: ignore[union-attr]
            except Exception as exc:
                log.warning("Valkey set live:vix failed: %s", exc)

    async def scrape_bse_insider_trades(self, ref_date: date | None = None) -> None:
        """Scrape BSE insider buys and emit one INSIDER_BUY per qualifying row."""
        if self._bse is None:
            return
        rows = await self._bse.get_insider_trades(ref_date or date.today())  # type: ignore[union-attr]
        for row in rows or []:
            self._emit(
                "INSIDER_BUY",
                symbol=row.get("company", ""),
                underlying_index=row.get("company", ""),
                confidence=70.0,
                tier_min=1,
                notional_inr=float(row.get("quantity", 0)) * float(row.get("price", 0)),
                source="bse",
            )
            self._store_alt_data("BSE_INSIDER", row)

    async def poll_block_deals(self, now: datetime | None = None) -> None:
        """Poll the block-deal window (08:45-09:00 IST only) and emit BLOCK_DEAL."""
        if not self._in_block_window(now):
            return
        if self._nse is None:
            return
        deals = await self._fetch_block_deals()
        for deal in deals:
            notional = float(deal.get("quantity", 0)) * float(deal.get("price", 0))
            avg = float(deal.get("avg_daily_notional", 0))
            if avg > 0 and notional > _BLOCK_DEAL_NOTIONAL_MULTIPLIER * avg:
                self._emit(
                    "BLOCK_DEAL",
                    symbol=deal.get("symbol", ""),
                    underlying_index=deal.get("symbol", ""),
                    confidence=80.0,
                    tier_min=1,
                    notional_inr=notional,
                )

    async def poll_bulk_deals(self) -> None:
        """Poll NSE/BSE bulk deals and emit BULK_DEAL for >0.5%-of-equity prints."""
        deals = await self._fetch_bulk_deals()
        for deal in deals:
            pct = float(deal.get("pct_of_equity", 0))
            if pct > _BULK_DEAL_PCT_OF_EQUITY:
                self._emit(
                    "BULK_DEAL",
                    symbol=deal.get("symbol", ""),
                    underlying_index=deal.get("symbol", ""),
                    confidence=70.0,
                    tier_min=1,
                    notional_inr=float(deal.get("quantity", 0)) * float(deal.get("price", 0)),
                )

    async def run_premarket_setup(self) -> None:
        """Stub for P2.2 — full SGX Nifty + futures gap analysis lands there."""
        log.info("pre-market setup job triggered (stub — filled in P2.2)")

    # ── Fetch helpers (overridable / network-isolated) ───────────────────────

    async def _fetch_block_deals(self) -> list[dict]:
        """Fetch raw block deals. Network-isolated so the window logic stays testable."""
        return []

    async def _fetch_bulk_deals(self) -> list[dict]:
        """Fetch raw bulk deals from NSE/BSE archives. Network-isolated for tests."""
        return []

    # ── Time helpers ─────────────────────────────────────────────────────────

    def _in_block_window(self, now: datetime | None = None) -> bool:
        now = now or _now_ist()
        if now.weekday() >= 5:  # weekend
            return False
        return _BLOCK_WINDOW_START <= now.time() <= _BLOCK_WINDOW_END

    def _nifty_down(self) -> bool:
        """True when the live Nifty change% in Valkey is negative."""
        if self._valkey is None:
            return False
        try:
            raw = self._valkey.get("live:nifty:change_pct")  # type: ignore[union-attr]
        except Exception:
            return False
        if raw is None:
            return False
        try:
            return float(raw) < 0
        except (ValueError, TypeError):
            return False

    # ── Persistence helpers ──────────────────────────────────────────────────

    def _store_fii_dii(self, data: dict) -> None:
        if self._ch is None:
            return
        try:
            self._ch.insert(  # type: ignore[union-attr]
                "flow.fii_dii_daily",
                [[
                    data.get("date", ""),
                    data.get("fii_buy_value", 0.0),
                    data.get("fii_sell_value", 0.0),
                    data.get("fii_net_value", 0.0),
                    data.get("dii_buy_value", 0.0),
                    data.get("dii_sell_value", 0.0),
                    data.get("dii_net_value", 0.0),
                    "nse_hidden_api",
                ]],
            )
        except Exception as exc:
            log.warning("ClickHouse insert fii_dii_daily failed: %s", exc)

    def _store_alt_data(self, source: str, row: dict) -> None:
        if self._ch is None:
            return
        try:
            self._ch.insert(  # type: ignore[union-attr]
                "flow.alternative_data",
                [[
                    str(date.today()),
                    source,
                    row.get("insider_name", row.get("symbol", "")),
                    float(row.get("quantity", 0)),
                    json.dumps(row),
                ]],
            )
        except Exception as exc:
            log.warning("ClickHouse insert alternative_data failed: %s", exc)

    # ── Signal emission ──────────────────────────────────────────────────────

    def _emit(
        self,
        signal_type: str,
        symbol: str,
        underlying_index: str,
        confidence: float,
        tier_min: int,
        fii_net_today: float = 0.0,
        notional_inr: float = 0.0,
        source: str = "nse_hidden",
    ) -> dict:
        """Build a FlowEvent dict and publish it to Redpanda flow.events.

        ``source`` is the B-DATA-1 provenance tag (ADR-0023): every signal the hub
        emits is derived from NSE-hidden APIs or BSE disclosures (FII/DII, bulk/block
        deals, insider buys), none from the Kite WebSocket — so the default is
        ``nse_hidden`` (and ``bse`` for BSE-sourced insider buys). None of these
        sources is in ``PAID_CLEARED_SOURCES``, so the paid delivery allowlist blocks
        them — they remain Tier-0 until their ToS path clears.
        """
        now = _now_ist()
        event = {
            "event_id": str(uuid.uuid4()),
            "timestamp_ms": int(now.timestamp() * 1000),
            "symbol": symbol,
            "underlying_index": underlying_index,
            "lot_size": 0,
            "expiry_series": "",
            "expiry_date": "",
            "strike": 0.0,
            "option_type": "",
            "is_index": underlying_index in INDEX_SYMBOLS,
            "oi_change": 0,
            "oi_5d_avg": 0.0,
            "pcr": 0.0,
            "iv_rank": 0.0,
            "signal_type": signal_type,
            "confidence": confidence,
            "india_vix": 0.0,
            "fii_net_today": fii_net_today,
            "max_pain": 0.0,
            "gex_total": 0.0,
            "days_to_expiry": 0,
            "notional_inr": notional_inr,
            "narrative": "",
            "tier_min": tier_min,
            "source": source,
        }
        self._publish(event)
        return event

    def _publish(self, event: dict) -> None:
        if self._kafka is None:
            log.debug(
                "NSEDataHub (no kafka): %s %s conf=%.0f",
                event["signal_type"], event["symbol"], event["confidence"],
            )
            return
        try:
            payload = json.dumps(event).encode()
            key = event["symbol"].encode()
            self._kafka.send("flow.events", payload, key=key)  # type: ignore[union-attr]
        except Exception as exc:
            log.error("Kafka send flow.events failed: %s", exc)
