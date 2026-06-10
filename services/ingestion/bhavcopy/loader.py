"""Batch-insert parsed Bhavcopy DataFrames into ClickHouse."""
import logging

import pandas as pd

logger = logging.getLogger(__name__)

_FO_COLUMNS = [
    "date",
    "symbol",
    "instrument_type",
    "expiry_date",
    "strike",
    "option_type",
    "open_price",
    "high_price",
    "low_price",
    "close_price",
    "settle_price",
    "contracts",
    "notional_lakh",
    "open_interest",
    "oi_change",
    "lot_size",
    "oi_5d_avg",
    "oi_5d_std",
]

_CM_COLUMNS = [
    "date",
    "symbol",
    "instrument_type",
    "open_price",
    "high_price",
    "low_price",
    "close_price",
    "volume",
    "traded_value_lakh",
    "delivery_pct",
    "delivery_30d_avg",
]


def _ensure_column(df: pd.DataFrame, col: str, default=None) -> pd.DataFrame:
    if col not in df.columns:
        df = df.copy()
        df[col] = default
    return df


class BhavcopyLoader:
    def __init__(self, clickhouse_client) -> None:
        self.client = clickhouse_client

    def load_fo(self, fo_df: pd.DataFrame) -> int:
        if fo_df.empty:
            return 0

        df = fo_df.copy()

        # Ensure 'date' column exists (derived from trade_date if missing)
        if "date" not in df.columns and "trade_date" in df.columns:
            df["date"] = pd.to_datetime(df["trade_date"]).dt.date

        for col in _FO_COLUMNS:
            df = _ensure_column(df, col)

        # Keep only expected columns in order
        df = df[[c for c in _FO_COLUMNS if c in df.columns]]

        # Convert nullable int columns
        for col in ("contracts", "open_interest", "oi_change", "lot_size"):
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        self.client.insert_df("flow.bhavcopy_daily", df)
        count = len(df)
        logger.info("Loaded %d F&O rows into flow.bhavcopy_daily", count)
        return count

    def load_cm(self, cm_df: pd.DataFrame) -> int:
        if cm_df.empty:
            return 0

        df = cm_df.copy()
        df["instrument_type"] = "EQ"

        if "date" not in df.columns and "trade_date" in df.columns:
            df["date"] = pd.to_datetime(df["trade_date"]).dt.date

        for col in _CM_COLUMNS:
            df = _ensure_column(df, col)

        df = df[[c for c in _CM_COLUMNS if c in df.columns]]

        for col in ("volume",):
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        self.client.insert_df("flow.bhavcopy_daily", df)
        count = len(df)
        logger.info("Loaded %d equity rows into flow.bhavcopy_daily", count)
        return count
