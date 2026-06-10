"""Parse NSE Bhavcopy CSVs and compute OI/delivery moving averages."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
import yaml

logger = logging.getLogger(__name__)

_LOT_SIZES_FILE = Path(__file__).parents[3] / "config" / "nse_lot_sizes.yml"

_FO_COLUMN_MAP = {
    "SYMBOL": "symbol",
    "INSTRUMENT": "instrument_type",
    "EXPIRY_DT": "expiry_date",
    "STRIKE_PR": "strike",
    "OPTION_TYP": "option_type",
    "OPEN": "open_price",
    "HIGH": "high_price",
    "LOW": "low_price",
    "CLOSE": "close_price",
    "SETTLE_PR": "settle_price",
    "CONTRACTS": "contracts",
    "VAL_INLAKH": "notional_lakh",
    "OPEN_INT": "open_interest",
    "CHG_IN_OI": "oi_change",
    "TIMESTAMP": "trade_date",
}

_VALID_INSTRUMENTS = {"OPTSTK", "OPTIDX", "FUTSTK", "FUTIDX"}


def _load_lot_sizes() -> dict[str, int]:
    if not _LOT_SIZES_FILE.exists():
        return {}
    with _LOT_SIZES_FILE.open() as f:
        data = yaml.safe_load(f)
    return {k: int(v) for k, v in (data or {}).items() if isinstance(v, (int, float))}


class BhavcopyCParser:
    def __init__(self) -> None:
        self._lot_sizes = _load_lot_sizes()

    def _get_lot_size(self, symbol: str) -> int | None:
        return self._lot_sizes.get(symbol.upper())

    def parse_fo_bhavcopy(self, csv_path: Path) -> pd.DataFrame:
        df = pd.read_csv(
            csv_path,
            na_values=["-", " -", "- "],
            dtype={
                "STRIKE_PR": float,
                "OPEN_INT": "Int64",
                "CHG_IN_OI": "Int64",
                "CONTRACTS": "Int64",
            },
        )

        # Normalise column names — strip whitespace
        df.columns = df.columns.str.strip()

        # Keep only columns we need (tolerate extra columns from different vintages)
        available = {c for c in _FO_COLUMN_MAP if c in df.columns}
        df = df[list(available)].rename(columns=_FO_COLUMN_MAP)

        # Filter to F&O instruments only
        df = df[df["instrument_type"].isin(_VALID_INSTRUMENTS)].copy()

        # Parse dates
        df["expiry_date"] = pd.to_datetime(
            df["expiry_date"], format="%d-%b-%Y", errors="coerce"
        )
        df["trade_date"] = pd.to_datetime(df["trade_date"], errors="coerce")

        # Attach lot size
        df["lot_size"] = df["symbol"].map(self._get_lot_size)

        return df.reset_index(drop=True)

    def parse_cm_bhavcopy(self, csv_path: Path) -> pd.DataFrame:
        df = pd.read_csv(csv_path)
        df.columns = df.columns.str.strip()

        rename = {
            "SYMBOL": "symbol",
            "SERIES": "series",
            "OPEN": "open_price",
            "HIGH": "high_price",
            "LOW": "low_price",
            "CLOSE": "close_price",
            "TOTTRDQTY": "volume",
            "TOTTRDVAL": "traded_value_lakh",
            "TIMESTAMP": "trade_date",
            "TOTALTRADES": "total_trades",
        }
        available = {c: rename[c] for c in rename if c in df.columns}
        df = df.rename(columns=available)

        if "series" in df.columns:
            df = df[df["series"] == "EQ"].copy()

        df["trade_date"] = pd.to_datetime(df.get("trade_date"), errors="coerce")

        return df.reset_index(drop=True)

    def merge_delivery(
        self, cm_df: pd.DataFrame, delivery_path: Path
    ) -> pd.DataFrame:
        if not delivery_path.exists():
            cm_df["delivery_pct"] = 0.0
            return cm_df

        try:
            del_df = pd.read_csv(delivery_path)
            del_df.columns = del_df.columns.str.strip()

            # Normalise symbol column name (varies across file vintages)
            sym_col = next(
                (c for c in del_df.columns if "symbol" in c.lower()), None
            )
            # Prefer "Delivery_to_Traded_Qty" (percentage) over raw "Delivery_Qty"
            pct_col = next(
                (c for c in del_df.columns if "traded" in c.lower()),
                next(
                    (
                        c
                        for c in del_df.columns
                        if "delivery" in c.lower() and "qty" in c.lower()
                    ),
                    None,
                ),
            )

            if sym_col and pct_col:
                del_df = del_df.rename(
                    columns={sym_col: "symbol", pct_col: "delivery_pct"}
                )[["symbol", "delivery_pct"]]
                del_df["delivery_pct"] = pd.to_numeric(
                    del_df["delivery_pct"], errors="coerce"
                ).fillna(0.0)
                cm_df = cm_df.merge(del_df, on="symbol", how="left")
                cm_df["delivery_pct"] = cm_df["delivery_pct"].fillna(0.0)
            else:
                cm_df["delivery_pct"] = 0.0
        except Exception as exc:
            logger.warning("Could not merge delivery file %s: %s", delivery_path, exc)
            cm_df["delivery_pct"] = 0.0

        return cm_df

    def compute_oi_moving_averages(
        self, fo_df: pd.DataFrame, clickhouse_client
    ) -> pd.DataFrame:
        """Attach oi_5d_avg / oi_5d_std to each row by querying ClickHouse history."""
        if fo_df.empty:
            fo_df["oi_5d_avg"] = pd.NA
            fo_df["oi_5d_std"] = pd.NA
            return fo_df

        avgs = []
        stds = []

        for _, row in fo_df.iterrows():
            try:
                result = clickhouse_client.query(
                    """
                    SELECT avg(open_interest), stddevPop(open_interest)
                    FROM flow.bhavcopy_daily
                    WHERE symbol = %(symbol)s
                      AND strike = %(strike)s
                      AND option_type = %(option_type)s
                      AND expiry_date = %(expiry_date)s
                      AND instrument_type = %(instrument_type)s
                    ORDER BY date DESC
                    LIMIT 5
                    """,
                    parameters={
                        "symbol": str(row.get("symbol", "")),
                        "strike": float(row.get("strike", 0) or 0),
                        "option_type": str(row.get("option_type", "") or ""),
                        "expiry_date": (
                            row["expiry_date"].date()
                            if pd.notna(row.get("expiry_date"))
                            else None
                        ),
                        "instrument_type": str(row.get("instrument_type", "")),
                    },
                )
                rows = result.result_rows
                avg_oi = float(rows[0][0]) if rows and rows[0][0] is not None else None
                std_oi = float(rows[0][1]) if rows and rows[0][1] is not None else None
            except Exception:
                avg_oi = None
                std_oi = None

            avgs.append(avg_oi)
            stds.append(std_oi)

        fo_df = fo_df.copy()
        fo_df["oi_5d_avg"] = avgs
        fo_df["oi_5d_std"] = stds
        return fo_df

    def compute_delivery_averages(
        self, cm_df: pd.DataFrame, clickhouse_client
    ) -> pd.DataFrame:
        """Attach delivery_30d_avg to each equity row from ClickHouse history."""
        if cm_df.empty:
            cm_df["delivery_30d_avg"] = pd.NA
            return cm_df

        avgs = []
        for _, row in cm_df.iterrows():
            try:
                result = clickhouse_client.query(
                    """
                    SELECT avg(delivery_pct)
                    FROM flow.bhavcopy_daily
                    WHERE symbol = %(symbol)s
                      AND instrument_type = 'EQ'
                    ORDER BY date DESC
                    LIMIT 30
                    """,
                    parameters={"symbol": str(row.get("symbol", ""))},
                )
                rows = result.result_rows
                avg_del = (
                    float(rows[0][0]) if rows and rows[0][0] is not None else None
                )
            except Exception:
                avg_del = None
            avgs.append(avg_del)

        cm_df = cm_df.copy()
        cm_df["delivery_30d_avg"] = avgs
        return cm_df
