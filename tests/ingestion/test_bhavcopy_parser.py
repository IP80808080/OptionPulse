"""Tests for BhavcopyCParser — fixture CSVs inline, no network calls."""
import io
import textwrap
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

from services.ingestion.bhavcopy.parser import BhavcopyCParser

# ---------------------------------------------------------------------------
# Fixtures — minimal CSVs that match real NSE column layouts
# ---------------------------------------------------------------------------

FO_CSV = textwrap.dedent(
    """\
    INSTRUMENT,SYMBOL,EXPIRY_DT,STRIKE_PR,OPTION_TYP,OPEN,HIGH,LOW,CLOSE,SETTLE_PR,CONTRACTS,VAL_INLAKH,OPEN_INT,CHG_IN_OI,TIMESTAMP
    OPTIDX,NIFTY,08-FEB-2024,21000.00,CE,315.00,330.00,305.00,318.50,318.50,12500,2000.00,1500000,50000,08-JAN-2024
    OPTIDX,NIFTY,08-FEB-2024,21000.00,PE,280.00,295.00,270.00,285.00,285.00,9800,1600.00,1200000,-30000,08-JAN-2024
    OPTIDX,BANKNIFTY,08-FEB-2024,47000.00,CE,410.00,430.00,400.00,420.00,420.00,5000,1100.00,800000,20000,08-JAN-2024
    FUTSTK,RELIANCE,25-JAN-2024,-,XX,2900.00,2920.00,2880.00,2910.00,2910.00,3000,870.00,400000,5000,08-JAN-2024
    FUTIDX,NIFTY,25-JAN-2024,-,XX,21500.00,21600.00,21400.00,21550.00,21550.00,50000,5000.00,5000000,100000,08-JAN-2024
    """
)

CM_CSV = textwrap.dedent(
    """\
    SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES
    RELIANCE,EQ,2900.00,2920.00,2880.00,2910.00,1500000,4365000000.00,08-JAN-2024,45000
    INFY,EQ,1500.00,1520.00,1490.00,1510.00,2000000,3020000000.00,08-JAN-2024,60000
    TCS,EQ,3700.00,3720.00,3680.00,3710.00,800000,2968000000.00,08-JAN-2024,25000
    HDFCBANK,XX,1500.00,1510.00,1490.00,1500.00,500000,750000000.00,08-JAN-2024,12000
    """
)

DELIVERY_CSV = textwrap.dedent(
    """\
    Symbol,Series,Delivery_Qty,Delivery_to_Traded_Qty
    RELIANCE,EQ,600000,40.00
    INFY,EQ,800000,40.00
    TCS,EQ,320000,40.00
    """
)


def _make_tmp_csv(content: str, tmp_path: Path, name: str) -> Path:
    p = tmp_path / name
    p.write_text(content)
    return p


@pytest.fixture
def parser():
    return BhavcopyCParser()


@pytest.fixture
def fo_csv(tmp_path):
    return _make_tmp_csv(FO_CSV, tmp_path, "fo_test.csv")


@pytest.fixture
def cm_csv(tmp_path):
    return _make_tmp_csv(CM_CSV, tmp_path, "cm_test.csv")


@pytest.fixture
def delivery_csv(tmp_path):
    return _make_tmp_csv(DELIVERY_CSV, tmp_path, "delivery_test.csv")


# ---------------------------------------------------------------------------
# F&O parsing tests
# ---------------------------------------------------------------------------

class TestParseFOBhavcopy:
    def test_filters_to_fo_instruments_only(self, parser, fo_csv):
        df = parser.parse_fo_bhavcopy(fo_csv)
        assert set(df["instrument_type"].unique()).issubset(
            {"OPTIDX", "OPTSTK", "FUTIDX", "FUTSTK"}
        )

    def test_renames_columns(self, parser, fo_csv):
        df = parser.parse_fo_bhavcopy(fo_csv)
        assert "symbol" in df.columns
        assert "open_interest" in df.columns
        assert "strike" in df.columns
        assert "option_type" in df.columns

    def test_parses_strike_as_float(self, parser, fo_csv):
        df = parser.parse_fo_bhavcopy(fo_csv)
        opt = df[df["instrument_type"].isin(["OPTIDX", "OPTSTK"])]
        assert opt["strike"].dtype == float

    def test_parses_expiry_as_datetime(self, parser, fo_csv):
        df = parser.parse_fo_bhavcopy(fo_csv)
        assert pd.api.types.is_datetime64_any_dtype(df["expiry_date"])

    def test_nifty_options_oi_values(self, parser, fo_csv):
        df = parser.parse_fo_bhavcopy(fo_csv)
        nifty_ce = df[
            (df["symbol"] == "NIFTY")
            & (df["option_type"] == "CE")
            & (df["strike"] == 21000.0)
        ]
        assert len(nifty_ce) == 1
        assert int(nifty_ce.iloc[0]["open_interest"]) == 1_500_000

    def test_oi_change_parsed_correctly(self, parser, fo_csv):
        df = parser.parse_fo_bhavcopy(fo_csv)
        nifty_pe = df[
            (df["symbol"] == "NIFTY")
            & (df["option_type"] == "PE")
            & (df["strike"] == 21000.0)
        ]
        assert int(nifty_pe.iloc[0]["oi_change"]) == -30_000

    def test_row_count(self, parser, fo_csv):
        df = parser.parse_fo_bhavcopy(fo_csv)
        assert len(df) == 5  # all 5 F&O rows pass instrument filter


# ---------------------------------------------------------------------------
# CM parsing tests
# ---------------------------------------------------------------------------

class TestParseCMBhavcopy:
    def test_filters_to_eq_series(self, parser, cm_csv):
        df = parser.parse_cm_bhavcopy(cm_csv)
        if "series" in df.columns:
            assert (df["series"] == "EQ").all()

    def test_renames_columns(self, parser, cm_csv):
        df = parser.parse_cm_bhavcopy(cm_csv)
        assert "symbol" in df.columns
        assert "close_price" in df.columns
        assert "volume" in df.columns

    def test_row_count_excludes_non_eq(self, parser, cm_csv):
        df = parser.parse_cm_bhavcopy(cm_csv)
        # HDFCBANK has SERIES=XX, should be excluded
        assert len(df) == 3

    def test_reliance_close_price(self, parser, cm_csv):
        df = parser.parse_cm_bhavcopy(cm_csv)
        rel = df[df["symbol"] == "RELIANCE"]
        assert float(rel.iloc[0]["close_price"]) == pytest.approx(2910.0)


# ---------------------------------------------------------------------------
# Delivery merge tests
# ---------------------------------------------------------------------------

class TestMergeDelivery:
    def test_adds_delivery_pct_column(self, parser, cm_csv, delivery_csv):
        cm_df = parser.parse_cm_bhavcopy(cm_csv)
        result = parser.merge_delivery(cm_df, delivery_csv)
        assert "delivery_pct" in result.columns

    def test_delivery_pct_values(self, parser, cm_csv, delivery_csv):
        cm_df = parser.parse_cm_bhavcopy(cm_csv)
        result = parser.merge_delivery(cm_df, delivery_csv)
        rel = result[result["symbol"] == "RELIANCE"]
        assert float(rel.iloc[0]["delivery_pct"]) == pytest.approx(40.0)

    def test_missing_delivery_file_defaults_to_zero(self, parser, cm_csv, tmp_path):
        cm_df = parser.parse_cm_bhavcopy(cm_csv)
        nonexistent = tmp_path / "no_delivery.csv"
        result = parser.merge_delivery(cm_df, nonexistent)
        assert "delivery_pct" in result.columns
        assert (result["delivery_pct"] == 0.0).all()


# ---------------------------------------------------------------------------
# OI moving average tests
# ---------------------------------------------------------------------------

class TestComputeOIMovingAverages:
    def _make_mock_ch(self, avg: float, std: float):
        mock_result = MagicMock()
        mock_result.result_rows = [(avg, std)]
        client = MagicMock()
        client.query.return_value = mock_result
        return client

    def test_attaches_oi_5d_avg_column(self, parser, fo_csv):
        df = parser.parse_fo_bhavcopy(fo_csv)
        ch = self._make_mock_ch(1_200_000.0, 50_000.0)
        result = parser.compute_oi_moving_averages(df, ch)
        assert "oi_5d_avg" in result.columns
        assert "oi_5d_std" in result.columns

    def test_oi_5d_avg_matches_mock(self, parser, fo_csv):
        df = parser.parse_fo_bhavcopy(fo_csv)
        ch = self._make_mock_ch(1_200_000.0, 50_000.0)
        result = parser.compute_oi_moving_averages(df, ch)
        assert result["oi_5d_avg"].iloc[0] == pytest.approx(1_200_000.0)

    def test_handles_clickhouse_exception_gracefully(self, parser, fo_csv):
        df = parser.parse_fo_bhavcopy(fo_csv)
        ch = MagicMock()
        ch.query.side_effect = RuntimeError("CH down")
        result = parser.compute_oi_moving_averages(df, ch)
        assert "oi_5d_avg" in result.columns
        assert result["oi_5d_avg"].iloc[0] is None


# ---------------------------------------------------------------------------
# Delivery average tests
# ---------------------------------------------------------------------------

class TestComputeDeliveryAverages:
    def test_attaches_delivery_30d_avg(self, parser, cm_csv, delivery_csv):
        cm_df = parser.parse_cm_bhavcopy(cm_csv)
        cm_df = parser.merge_delivery(cm_df, delivery_csv)

        mock_result = MagicMock()
        mock_result.result_rows = [(38.5,)]
        ch = MagicMock()
        ch.query.return_value = mock_result

        result = parser.compute_delivery_averages(cm_df, ch)
        assert "delivery_30d_avg" in result.columns
        assert result["delivery_30d_avg"].iloc[0] == pytest.approx(38.5)
