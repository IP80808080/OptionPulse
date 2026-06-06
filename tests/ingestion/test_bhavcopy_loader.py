"""Tests for BhavcopyLoader — mock ClickHouse client, verify insert_df calls."""
import textwrap
from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pandas as pd
import pytest

from services.ingestion.bhavcopy.loader import BhavcopyLoader, _FO_COLUMNS, _CM_COLUMNS

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_fo_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "trade_date": ["2024-01-08"],
            "symbol": ["NIFTY"],
            "instrument_type": ["OPTIDX"],
            "expiry_date": [pd.Timestamp("2024-02-08")],
            "strike": [21000.0],
            "option_type": ["CE"],
            "open_price": [315.0],
            "high_price": [330.0],
            "low_price": [305.0],
            "close_price": [318.5],
            "settle_price": [318.5],
            "contracts": [12500],
            "notional_lakh": [2000.0],
            "open_interest": [1_500_000],
            "oi_change": [50_000],
            "lot_size": [75],
            "oi_5d_avg": [1_400_000.0],
            "oi_5d_std": [40_000.0],
        }
    )


def _make_cm_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "trade_date": ["2024-01-08"],
            "symbol": ["RELIANCE"],
            "open_price": [2900.0],
            "high_price": [2920.0],
            "low_price": [2880.0],
            "close_price": [2910.0],
            "volume": [1_500_000],
            "traded_value_lakh": [43650.0],
            "delivery_pct": [40.0],
            "delivery_30d_avg": [38.5],
        }
    )


@pytest.fixture
def mock_ch():
    return MagicMock()


@pytest.fixture
def loader(mock_ch):
    return BhavcopyLoader(mock_ch)


# ---------------------------------------------------------------------------
# load_fo tests
# ---------------------------------------------------------------------------

class TestLoadFO:
    def test_calls_insert_df_once(self, loader, mock_ch):
        df = _make_fo_df()
        loader.load_fo(df)
        mock_ch.insert_df.assert_called_once()

    def test_insert_df_table_name(self, loader, mock_ch):
        loader.load_fo(_make_fo_df())
        table_arg = mock_ch.insert_df.call_args[0][0]
        assert table_arg == "flow.bhavcopy_daily"

    def test_returns_row_count(self, loader, mock_ch):
        df = _make_fo_df()
        count = loader.load_fo(df)
        assert count == 1

    def test_empty_df_returns_zero(self, loader, mock_ch):
        count = loader.load_fo(pd.DataFrame())
        assert count == 0
        mock_ch.insert_df.assert_not_called()

    def test_date_column_derived_from_trade_date(self, loader, mock_ch):
        df = _make_fo_df()
        loader.load_fo(df)
        inserted_df = mock_ch.insert_df.call_args[0][1]
        assert "date" in inserted_df.columns

    def test_only_expected_columns_passed(self, loader, mock_ch):
        loader.load_fo(_make_fo_df())
        inserted_df = mock_ch.insert_df.call_args[0][1]
        # All required FO columns present
        for col in _FO_COLUMNS:
            if col not in ("oi_5d_avg", "oi_5d_std"):  # optional — may be None
                assert col in inserted_df.columns, f"Missing column: {col}"

    def test_no_unexpected_columns(self, loader, mock_ch):
        loader.load_fo(_make_fo_df())
        inserted_df = mock_ch.insert_df.call_args[0][1]
        extra = set(inserted_df.columns) - set(_FO_COLUMNS)
        assert not extra, f"Unexpected columns: {extra}"


# ---------------------------------------------------------------------------
# load_cm tests
# ---------------------------------------------------------------------------

class TestLoadCM:
    def test_calls_insert_df_once(self, loader, mock_ch):
        loader.load_cm(_make_cm_df())
        mock_ch.insert_df.assert_called_once()

    def test_instrument_type_set_to_eq(self, loader, mock_ch):
        loader.load_cm(_make_cm_df())
        inserted_df = mock_ch.insert_df.call_args[0][1]
        assert (inserted_df["instrument_type"] == "EQ").all()

    def test_returns_row_count(self, loader, mock_ch):
        count = loader.load_cm(_make_cm_df())
        assert count == 1

    def test_empty_df_returns_zero(self, loader, mock_ch):
        count = loader.load_cm(pd.DataFrame())
        assert count == 0
        mock_ch.insert_df.assert_not_called()

    def test_only_expected_columns_passed(self, loader, mock_ch):
        loader.load_cm(_make_cm_df())
        inserted_df = mock_ch.insert_df.call_args[0][1]
        for col in _CM_COLUMNS:
            assert col in inserted_df.columns, f"Missing column: {col}"

    def test_no_unexpected_columns(self, loader, mock_ch):
        loader.load_cm(_make_cm_df())
        inserted_df = mock_ch.insert_df.call_args[0][1]
        extra = set(inserted_df.columns) - set(_CM_COLUMNS)
        assert not extra, f"Unexpected columns: {extra}"
