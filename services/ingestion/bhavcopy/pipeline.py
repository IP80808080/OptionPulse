"""Orchestrate Bhavcopy download → parse → load; schedule daily 18:30 IST cron."""
from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path

import yaml
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from .downloader import BhavcopyCDownloader, trading_days_in_range
from .loader import BhavcopyLoader
from .parser import BhavcopyCParser

logger = logging.getLogger(__name__)

_HOLIDAYS_FILE = Path(__file__).parents[3] / "config" / "nse_holidays.yml"


def _load_holidays() -> set[date]:
    if not _HOLIDAYS_FILE.exists():
        return set()
    with _HOLIDAYS_FILE.open() as f:
        data = yaml.safe_load(f)
    holidays: set[date] = set()
    for key, dates in (data or {}).items():
        if key.startswith("holidays_"):
            for d in (dates or []):
                holidays.add(date.fromisoformat(str(d)))
    return holidays


def most_recent_trading_day() -> date:
    """Return the most recent NSE trading day (may be today or earlier)."""
    holidays = _load_holidays()
    candidate = date.today()
    for _ in range(14):  # look back at most 2 weeks
        if candidate.weekday() < 5 and candidate not in holidays:
            return candidate
        candidate -= timedelta(days=1)
    return candidate  # fallback


class BhavcopyCPipeline:
    def __init__(
        self,
        clickhouse_client=None,
        storage_path: str | Path = "/data/bhavcopy",
    ) -> None:
        self.downloader = BhavcopyCDownloader(storage_path)
        self.parser = BhavcopyCParser()
        self.loader = BhavcopyLoader(clickhouse_client) if clickhouse_client else None
        self._ch_client = clickhouse_client
        self._scheduler: AsyncIOScheduler | None = None

    def start_scheduler(self) -> None:
        """Start the APScheduler background scheduler for daily 18:30 IST runs."""
        self._scheduler = AsyncIOScheduler(timezone="Asia/Kolkata")
        self._scheduler.add_job(
            self.run_daily,
            CronTrigger(hour=18, minute=30, timezone="Asia/Kolkata"),
            id="bhavcopy_daily",
            replace_existing=True,
        )
        self._scheduler.start()
        logger.info("Bhavcopy daily scheduler started (18:30 IST)")

    def stop_scheduler(self) -> None:
        if self._scheduler and self._scheduler.running:
            self._scheduler.shutdown(wait=False)

    async def run_daily(self) -> dict:
        """Download, parse, and load Bhavcopy for the most recent trading day."""
        d = most_recent_trading_day()
        logger.info("Running daily Bhavcopy pipeline for %s", d)

        path_fo = await self.downloader.download_fo_bhavcopy(d)
        path_cm = await self.downloader.download_cm_bhavcopy(d)
        path_del = await self.downloader.download_delivery(d)

        fo_df = self.parser.parse_fo_bhavcopy(path_fo)
        cm_df = self.parser.parse_cm_bhavcopy(path_cm)
        cm_df = self.parser.merge_delivery(cm_df, path_del)

        if self._ch_client:
            fo_df = self.parser.compute_oi_moving_averages(fo_df, self._ch_client)
            cm_df = self.parser.compute_delivery_averages(cm_df, self._ch_client)
            n_fo = self.loader.load_fo(fo_df)
            n_cm = self.loader.load_cm(cm_df)
        else:
            n_fo = len(fo_df)
            n_cm = len(cm_df)

        msg = f"Bhavcopy loaded: {n_fo} F&O rows + {n_cm} equity rows for {d}"
        logger.info(msg)
        return {"date": d.isoformat(), "fo_rows": n_fo, "cm_rows": n_cm}

    async def run_backfill(self, years: int = 5) -> None:
        """Download and load 5 years of historical Bhavcopy data."""
        end = date.today()
        start = end - timedelta(days=365 * years)
        days = trading_days_in_range(start, end)
        logger.info("Backfill: processing %d trading days", len(days))

        await self.downloader.backfill(start, end)

        for i, d in enumerate(days):
            try:
                await self._process_day(d)
            except Exception as exc:
                logger.error("Backfill failed for %s: %s", d, exc)
            if (i + 1) % 50 == 0:
                logger.info("Backfill progress: %d / %d days", i + 1, len(days))

        logger.info("Backfill complete")

    async def _process_day(self, d: date) -> None:
        fo_path = self.downloader.storage_path / "fo" / f"{d.isoformat()}.csv"
        cm_path = self.downloader.storage_path / "cm" / f"{d.isoformat()}.csv"
        del_path = self.downloader.storage_path / "delivery" / f"{d.isoformat()}.csv"

        if not fo_path.exists() or not cm_path.exists():
            logger.warning("Skipping %s — Bhavcopy files missing", d)
            return

        fo_df = self.parser.parse_fo_bhavcopy(fo_path)
        cm_df = self.parser.parse_cm_bhavcopy(cm_path)
        cm_df = self.parser.merge_delivery(cm_df, del_path)

        if self._ch_client and self.loader:
            fo_df = self.parser.compute_oi_moving_averages(fo_df, self._ch_client)
            cm_df = self.parser.compute_delivery_averages(cm_df, self._ch_client)
            self.loader.load_fo(fo_df)
            self.loader.load_cm(cm_df)
