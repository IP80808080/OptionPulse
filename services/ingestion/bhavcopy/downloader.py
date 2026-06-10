"""Download NSE F&O, cash-market, and delivery Bhavcopy files."""
from __future__ import annotations

import asyncio
import logging
import zipfile
from datetime import date, timedelta
from pathlib import Path

import aiohttp
import yaml
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed

logger = logging.getLogger(__name__)

# NSE archive URL patterns — two layouts exist depending on vintage
_FO_ARCHIVE_URL = (
    "https://archives.nseindia.com/content/historical/DERIVATIVES"
    "/{year}/{month}/fo{date}bhav.csv.zip"
)
_CM_ARCHIVE_URL = (
    "https://archives.nseindia.com/content/historical/EQUITIES"
    "/{year}/{month}/cm{date}bhav.csv.zip"
)
_FO_DAILY_URL = (
    "https://archives.nseindia.com/content/fo"
    "/BhavCopy_NSE_FO_0_0_0_{date}_F_0000.csv.zip"
)
_CM_DAILY_URL = (
    "https://archives.nseindia.com/content/cm"
    "/BhavCopy_NSE_CM_0_0_0_{date}_F_0000.csv.zip"
)
_DELIVERY_URL = (
    "https://archives.nseindia.com/products/content/sec_del_eq_{date}.csv"
)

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


def _is_trading_day(d: date, holidays: set[date]) -> bool:
    return d.weekday() < 5 and d not in holidays


def trading_days_in_range(start: date, end: date) -> list[date]:
    """Return all NSE trading days between start and end inclusive."""
    holidays = _load_holidays()
    out = []
    cur = start
    while cur <= end:
        if _is_trading_day(cur, holidays):
            out.append(cur)
        cur += timedelta(days=1)
    return out


class BhavcopyCDownloader:
    def __init__(self, storage_path: str | Path = "/data/bhavcopy") -> None:
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        (self.storage_path / "fo").mkdir(exist_ok=True)
        (self.storage_path / "cm").mkdir(exist_ok=True)
        (self.storage_path / "delivery").mkdir(exist_ok=True)
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={"User-Agent": "Mozilla/5.0 (compatible; OptionPulse/1.0)"}
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_fixed(5),
        retry=retry_if_exception_type(aiohttp.ClientError),
        reraise=True,
    )
    async def _download_url(self, url: str, dest: Path) -> None:
        session = await self._get_session()
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=60)) as resp:
            resp.raise_for_status()
            with dest.open("wb") as f:
                async for chunk in resp.content.iter_chunked(65536):
                    f.write(chunk)

    def _extract_zip(self, zip_path: Path) -> Path:
        """Extract the single CSV from a ZIP and return the CSV path."""
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
            csv_name = next(n for n in names if n.lower().endswith(".csv"))
            zf.extract(csv_name, zip_path.parent)
        return zip_path.parent / csv_name

    def _fo_archive_date_str(self, d: date) -> str:
        return d.strftime("%d%b%Y").upper()  # e.g. 08JAN2024

    def _daily_date_str(self, d: date) -> str:
        return d.strftime("%d%m%Y")  # e.g. 08012024

    async def download_fo_bhavcopy(self, d: date) -> Path:
        """Download F&O Bhavcopy for trading day d. Idempotent."""
        csv_path = self.storage_path / "fo" / f"{d.isoformat()}.csv"
        if csv_path.exists():
            logger.debug("F&O Bhavcopy already exists: %s", csv_path)
            return csv_path

        zip_path = self.storage_path / "fo" / f"{d.isoformat()}.csv.zip"

        # Try newer daily-URL format first
        daily_url = _FO_DAILY_URL.format(date=self._daily_date_str(d))
        archive_url = _FO_ARCHIVE_URL.format(
            year=d.year,
            month=d.strftime("%b").upper(),
            date=self._fo_archive_date_str(d),
        )

        for url in (daily_url, archive_url):
            try:
                await self._download_url(url, zip_path)
                csv_path = self._extract_zip(zip_path)
                logger.info("Downloaded F&O Bhavcopy for %s from %s", d, url)
                return csv_path
            except Exception as exc:
                logger.warning("F&O download failed from %s: %s", url, exc)

        raise RuntimeError(f"Could not download F&O Bhavcopy for {d}")

    async def download_cm_bhavcopy(self, d: date) -> Path:
        """Download equity cash-market Bhavcopy for trading day d."""
        csv_path = self.storage_path / "cm" / f"{d.isoformat()}.csv"
        if csv_path.exists():
            return csv_path

        zip_path = self.storage_path / "cm" / f"{d.isoformat()}.csv.zip"

        daily_url = _CM_DAILY_URL.format(date=self._daily_date_str(d))
        archive_url = _CM_ARCHIVE_URL.format(
            year=d.year,
            month=d.strftime("%b").upper(),
            date=self._fo_archive_date_str(d),
        )

        for url in (daily_url, archive_url):
            try:
                await self._download_url(url, zip_path)
                csv_path = self._extract_zip(zip_path)
                logger.info("Downloaded CM Bhavcopy for %s", d)
                return csv_path
            except Exception as exc:
                logger.warning("CM download failed from %s: %s", url, exc)

        raise RuntimeError(f"Could not download CM Bhavcopy for {d}")

    async def download_delivery(self, d: date) -> Path:
        """Download NSE delivery data for trading day d."""
        dest = self.storage_path / "delivery" / f"{d.isoformat()}.csv"
        if dest.exists():
            return dest

        url = _DELIVERY_URL.format(date=self._daily_date_str(d))
        try:
            await self._download_url(url, dest)
            logger.info("Downloaded delivery data for %s", d)
        except Exception as exc:
            logger.warning("Delivery download failed for %s: %s", d, exc)
            # Delivery file is optional — return non-existent path; parser handles missing
        return dest

    async def backfill(self, start: date, end: date) -> None:
        """Download all three files for every trading day in [start, end]."""
        days = trading_days_in_range(start, end)
        logger.info("Backfill: %d trading days from %s to %s", len(days), start, end)
        sem = asyncio.Semaphore(5)

        async def _fetch_day(d: date) -> None:
            async with sem:
                try:
                    await self.download_fo_bhavcopy(d)
                    await self.download_cm_bhavcopy(d)
                    await self.download_delivery(d)
                except Exception as exc:
                    logger.error("Backfill failed for %s: %s", d, exc)

        await asyncio.gather(*[_fetch_day(d) for d in days])
        logger.info("Backfill complete")
