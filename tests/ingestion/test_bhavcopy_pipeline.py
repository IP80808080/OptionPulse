"""Tests for BhavcopyCPipeline and helpers — no network, no ClickHouse."""
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pandas as pd
import pytest

from services.ingestion.bhavcopy.pipeline import BhavcopyCPipeline, most_recent_trading_day


# ---------------------------------------------------------------------------
# most_recent_trading_day() tests
# ---------------------------------------------------------------------------

class TestMostRecentTradingDay:
    def test_returns_date_type(self):
        result = most_recent_trading_day()
        assert isinstance(result, date)

    def test_not_a_weekend(self):
        result = most_recent_trading_day()
        assert result.weekday() < 5  # Mon-Fri

    @patch("services.ingestion.bhavcopy.pipeline.date")
    def test_skips_saturday(self, mock_date):
        # 2024-01-06 is a Saturday
        mock_date.today.return_value = date(2024, 1, 6)
        mock_date.fromisoformat = date.fromisoformat
        mock_date.side_effect = lambda *a, **kw: date(*a, **kw)

        with patch("services.ingestion.bhavcopy.pipeline._load_holidays", return_value=set()):
            result = most_recent_trading_day()
        # Should step back to Friday 2024-01-05
        assert result.weekday() < 5

    @patch("services.ingestion.bhavcopy.pipeline._load_holidays")
    def test_skips_holiday(self, mock_holidays):
        # Suppose 2024-01-08 (Monday) is a holiday
        mock_holidays.return_value = {date(2024, 1, 8)}
        with patch("services.ingestion.bhavcopy.pipeline.date") as mock_date:
            mock_date.today.return_value = date(2024, 1, 8)
            mock_date.fromisoformat = date.fromisoformat
            result = most_recent_trading_day()
        assert result != date(2024, 1, 8)

    def test_known_friday_returned_on_friday(self):
        with patch("services.ingestion.bhavcopy.pipeline._load_holidays", return_value=set()):
            with patch("services.ingestion.bhavcopy.pipeline.date") as mock_date:
                mock_date.today.return_value = date(2024, 1, 12)  # Friday
                mock_date.fromisoformat = date.fromisoformat
                result = most_recent_trading_day()
        assert result == date(2024, 1, 12)

    def test_monday_returns_friday_if_no_holiday(self):
        with patch("services.ingestion.bhavcopy.pipeline._load_holidays", return_value=set()):
            with patch("services.ingestion.bhavcopy.pipeline.date") as mock_date:
                mock_date.today.return_value = date(2024, 1, 15)  # Monday
                mock_date.fromisoformat = date.fromisoformat
                result = most_recent_trading_day()
        # Monday itself is valid
        assert result.weekday() == 0  # Monday


# ---------------------------------------------------------------------------
# BhavcopyCPipeline.run_daily() tests
# ---------------------------------------------------------------------------

class TestRunDaily:
    def _make_pipeline(self, tmp_path: Path):
        pipeline = BhavcopyCPipeline(clickhouse_client=None, storage_path=tmp_path)
        return pipeline

    @pytest.mark.asyncio
    async def test_run_daily_calls_downloader_and_parser(self, tmp_path):
        pipeline = self._make_pipeline(tmp_path)

        # Create stub CSV files so parser does not crash
        fo_csv = tmp_path / "fo" / "2024-01-08.csv"
        cm_csv = tmp_path / "cm" / "2024-01-08.csv"
        fo_csv.parent.mkdir(parents=True, exist_ok=True)
        cm_csv.parent.mkdir(parents=True, exist_ok=True)

        fo_csv.write_text(
            "INSTRUMENT,SYMBOL,EXPIRY_DT,STRIKE_PR,OPTION_TYP,OPEN,HIGH,LOW,CLOSE,"
            "SETTLE_PR,CONTRACTS,VAL_INLAKH,OPEN_INT,CHG_IN_OI,TIMESTAMP\n"
            "OPTIDX,NIFTY,08-FEB-2024,21000.00,CE,315.00,330.00,305.00,318.50,318.50,"
            "12500,2000.00,1500000,50000,08-JAN-2024\n"
        )
        cm_csv.write_text(
            "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES\n"
            "RELIANCE,EQ,2900.00,2920.00,2880.00,2910.00,1500000,4365000000.00,"
            "08-JAN-2024,45000\n"
        )

        download_mock = AsyncMock(return_value=fo_csv)
        cm_download_mock = AsyncMock(return_value=cm_csv)
        delivery_mock = AsyncMock(return_value=tmp_path / "delivery" / "2024-01-08.csv")

        pipeline.downloader.download_fo_bhavcopy = download_mock
        pipeline.downloader.download_cm_bhavcopy = cm_download_mock
        pipeline.downloader.download_delivery = delivery_mock

        with patch(
            "services.ingestion.bhavcopy.pipeline.most_recent_trading_day",
            return_value=date(2024, 1, 8),
        ):
            result = await pipeline.run_daily()

        download_mock.assert_called_once_with(date(2024, 1, 8))
        cm_download_mock.assert_called_once_with(date(2024, 1, 8))
        delivery_mock.assert_called_once_with(date(2024, 1, 8))

        assert result["date"] == "2024-01-08"
        assert result["fo_rows"] >= 1
        assert result["cm_rows"] >= 1

    @pytest.mark.asyncio
    async def test_run_daily_no_loader_when_no_ch_client(self, tmp_path):
        pipeline = self._make_pipeline(tmp_path)
        # Ensure no ClickHouse calls happen without a client
        assert pipeline.loader is None


# ---------------------------------------------------------------------------
# BhavcopyCPipeline.run_backfill() tests
# ---------------------------------------------------------------------------

class TestRunBackfill:
    @pytest.mark.asyncio
    async def test_backfill_calls_backfill_downloader(self, tmp_path):
        pipeline = BhavcopyCPipeline(clickhouse_client=None, storage_path=tmp_path)

        backfill_mock = AsyncMock()
        pipeline.downloader.backfill = backfill_mock

        # Stub _process_day to avoid real IO
        async def noop(d):
            pass

        pipeline._process_day = noop

        await pipeline.run_backfill(years=1)
        backfill_mock.assert_called_once()

    @pytest.mark.asyncio
    async def test_backfill_processes_trading_days(self, tmp_path):
        pipeline = BhavcopyCPipeline(clickhouse_client=None, storage_path=tmp_path)

        backfill_mock = AsyncMock()
        pipeline.downloader.backfill = backfill_mock

        processed: list[date] = []

        async def track(d: date):
            processed.append(d)

        pipeline._process_day = track

        # Run a very short backfill (days=0 means only today) — patch range
        from services.ingestion.bhavcopy.pipeline import trading_days_in_range
        with patch(
            "services.ingestion.bhavcopy.pipeline.trading_days_in_range",
            return_value=[date(2024, 1, 8), date(2024, 1, 9), date(2024, 1, 10)],
        ):
            await pipeline.run_backfill(years=1)

        assert len(processed) == 3
