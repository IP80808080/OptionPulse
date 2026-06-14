"""
BacktestEngine — FOUNDER-only (Tier 0) historical signal replay.

Replays a past trading day from `flow.oi_snapshots` (3-minute option-chain
snapshots we already store), applies the deterministic, snapshot-derivable signal
detectors, and attributes the subsequent underlying price move (15m / 30m / EOD) to
each fired signal. The output is a per-signal-type measurement table of what already
happened — never a prediction, never delivered to a subscriber.

Compliance (boundary-guardian, FOUNDER.2 — ALLOW + 4 conditions, all applied):
  • B-AI-1 / B-CMP-1: the output is HISTORICAL measurement, founder-only. The
    `_HIT_DIRECTION` map (which way a signal type historically implied) is INTERNAL
    scoring only — it never appears in any output string, log, or write. Price moves
    render as signed floats (`+1.24%`), never "up"/"positive"/"bullish". No
    "expected"/"target"/"forecast" in any label. Dynamic output values are checked
    against the advice-filter (see report.py + the tests); the static column-header
    literals are exempt because the filter intentionally over-blocks the word
    "signal" (ADR-0002) and "Signal Type" is a fixed, review-time string.
  • B-CMP-2: read-only — no write to any append-only compliance table.
  • B-CMP-3 / no delivery: this is a local CLI; `BacktestReport` is never wired into
    any delivery channel (WhatsApp/Telegram/email/Redpanda).

Scope (no silent cap): the replay covers the signal types that are deterministically
derivable from `oi_snapshots` alone — OI_SPIKE, OI_VELOCITY, PCR_EXTREME, PUT_WRITING,
CALL_WRITING. The remaining signal types depend on feeds not present in a single
option-chain snapshot (FII/DII flow, India VIX, YouTube/Telegram, bulk/block deals,
delivery %, sector rotation) and are out of scope for snapshot replay. The accuracy
table itself is signal-type-agnostic — any signal type present in `signals_fired`
gets a row — so the engine extends cleanly when more replay sources are added.
"""
from __future__ import annotations

from collections import OrderedDict, defaultdict
from datetime import date as date_cls
from datetime import timedelta

import pandas as pd

from .report import BacktestReport

# Thresholds mirror services/classifier/config/thresholds.toml (kept as constants so
# the backtest is self-contained and deterministic — no file read at replay time).
SPIKE_MULTIPLIER = 5.0          # oi_delta > 5x running-mean |oi_delta| => OI_SPIKE
SPIKE_MIN_SAMPLES = 3           # need a baseline before a spike can be declared
VELOCITY_INDEX = 100_000        # oi_delta_rate (lots/min) on an index strike
VELOCITY_STOCK = 10_000         # oi_delta_rate on a stock strike
PCR_EXTREME_LOW = 0.5
PCR_EXTREME_HIGH = 1.5

_INDEX_SYMBOLS = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"}

# INTERNAL ONLY — never rendered, logged, or stored. +1 = a subsequent rise counts as
# a "hit", -1 = a subsequent fall counts as a "hit". Used solely to compute hit_rate.
_HIT_DIRECTION = {
    "OI_SPIKE": 1,
    "OI_VELOCITY": 1,
    "PCR_EXTREME": -1,   # call-heavy extreme historically preceded mean-reversion down
    "PUT_WRITING": 1,    # puts written = support => up
    "CALL_WRITING": -1,  # calls written = resistance => down
}

_DETECTORS = ("OI_SPIKE", "OI_VELOCITY", "PCR_EXTREME", "PUT_WRITING", "CALL_WRITING")


class _ReplayState:
    """Carry-forward state across snapshots for a single replay."""

    def __init__(self) -> None:
        # (symbol, strike, option_type) -> running sum + count of |oi_delta|
        self.oi_delta_sum: dict[tuple, float] = defaultdict(float)
        self.oi_delta_n: dict[tuple, int] = defaultdict(int)
        # (symbol, strike, option_type) -> previous snapshot last_price
        self.prev_price: dict[tuple, float] = {}


class BacktestEngine:
    def __init__(self, ch_client=None) -> None:
        self._ch = ch_client

    # ── public API ───────────────────────────────────────────────────────────────

    def run(self, date, signal_types: list[str] | None = None) -> BacktestReport:
        rows = self._load_snapshots(date)
        snapshots = self._group_by_time(rows)
        spot_series = self._build_spot_series(rows)

        wanted = set(signal_types) if signal_types else set(_DETECTORS)
        state = _ReplayState()
        fired: list[dict] = []
        for ts, snap_rows in snapshots.items():
            fired.extend(self._detect(ts, snap_rows, state, wanted))

        for sig in fired:
            self._attribute(sig, spot_series)

        table = self.compute_accuracy_table(fired)
        summary = {
            "total_signals": len(fired),
            "signal_types": int(table.shape[0]) if not table.empty else 0,
            "snapshots": len(snapshots),
        }
        return BacktestReport(
            date=date, signals_fired=fired, accuracy_table=table, summary_stats=summary
        )

    def compute_accuracy_table(self, signals: list[dict]) -> pd.DataFrame:
        cols = [
            "signal_type",
            "count",
            "avg_confidence",
            "avg_pct_move_15min",
            "avg_pct_move_30min",
            "hit_rate_positive",
        ]
        if not signals:
            return pd.DataFrame(columns=cols)

        df = pd.DataFrame(signals)
        out = []
        for sig_type, grp in df.groupby("signal_type"):
            moves15 = grp["pct_move_15min"].dropna()
            moves30 = grp["pct_move_30min"].dropna()
            hits = grp["is_hit"].dropna()
            out.append(
                {
                    "signal_type": sig_type,
                    "count": int(len(grp)),
                    "avg_confidence": round(float(grp["confidence"].mean()), 1),
                    "avg_pct_move_15min": round(float(moves15.mean()), 3)
                    if len(moves15)
                    else None,
                    "avg_pct_move_30min": round(float(moves30.mean()), 3)
                    if len(moves30)
                    else None,
                    "hit_rate_positive": round(100.0 * float(hits.mean()), 1)
                    if len(hits)
                    else None,
                }
            )
        return pd.DataFrame(out, columns=cols).sort_values(
            "hit_rate_positive", ascending=False, na_position="last"
        ).reset_index(drop=True)

    # ── data loading ─────────────────────────────────────────────────────────────

    def _load_snapshots(self, date) -> list[dict]:
        if self._ch is None:
            return []
        day = date.isoformat() if hasattr(date, "isoformat") else str(date)
        try:
            result = self._ch.query(
                "SELECT snapshot_time, symbol, strike, option_type, oi, oi_delta, "
                "oi_delta_rate, last_price, pcr, underlying_price "
                "FROM flow.oi_snapshots "
                f"WHERE toDate(snapshot_time) = '{day}' "
                "ORDER BY snapshot_time, symbol, strike, option_type"
            )
            raw = result.result_rows if hasattr(result, "result_rows") else list(result)
        except Exception:
            return []
        keys = (
            "snapshot_time",
            "symbol",
            "strike",
            "option_type",
            "oi",
            "oi_delta",
            "oi_delta_rate",
            "last_price",
            "pcr",
            "underlying_price",
        )
        return [dict(zip(keys, r)) for r in raw]

    @staticmethod
    def _group_by_time(rows: list[dict]) -> "OrderedDict[object, list[dict]]":
        grouped: OrderedDict[object, list[dict]] = OrderedDict()
        for r in rows:
            grouped.setdefault(r["snapshot_time"], []).append(r)
        return grouped

    @staticmethod
    def _build_spot_series(rows: list[dict]) -> dict[str, list[tuple]]:
        """symbol -> sorted [(snapshot_time, underlying_price)] (deduped per time)."""
        seen: dict[str, dict] = defaultdict(dict)
        for r in rows:
            price = r.get("underlying_price")
            if price:
                seen[r["symbol"]][r["snapshot_time"]] = float(price)
        return {sym: sorted(d.items()) for sym, d in seen.items()}

    # ── detection ────────────────────────────────────────────────────────────────

    def _detect(
        self, ts, snap_rows: list[dict], state: _ReplayState, wanted: set
    ) -> list[dict]:
        fired: list[dict] = []
        # PCR is a per-(symbol,snapshot) value — fire at most once per symbol.
        pcr_seen: set = set()
        for r in snap_rows:
            sym = r["symbol"]
            strike = r.get("strike")
            opt = r.get("option_type") or ""
            key = (sym, strike, opt)
            oi_delta = r.get("oi_delta") or 0
            last_price = r.get("last_price") or 0.0

            # OI_SPIKE — oi_delta exceeds SPIKE_MULTIPLIER x running mean |oi_delta|.
            if "OI_SPIKE" in wanted and state.oi_delta_n[key] >= SPIKE_MIN_SAMPLES:
                mean = state.oi_delta_sum[key] / state.oi_delta_n[key]
                if mean > 0 and oi_delta > 0 and oi_delta >= SPIKE_MULTIPLIER * mean:
                    fired.append(
                        self._mk(ts, sym, "OI_SPIKE", strike, opt,
                                 min(100.0, oi_delta / mean * 10.0))
                    )

            # OI_VELOCITY — oi_delta_rate beyond the index/stock lots-per-min floor.
            if "OI_VELOCITY" in wanted:
                rate = r.get("oi_delta_rate") or 0.0
                floor = VELOCITY_INDEX if sym in _INDEX_SYMBOLS else VELOCITY_STOCK
                if rate >= floor:
                    fired.append(
                        self._mk(ts, sym, "OI_VELOCITY", strike, opt,
                                 min(100.0, rate / floor * 50.0))
                    )

            # PUT_WRITING / CALL_WRITING — OI added while premium rises on that side.
            prev = state.prev_price.get(key)
            if oi_delta > 0 and prev is not None and last_price > prev:
                if opt == "PE" and "PUT_WRITING" in wanted:
                    fired.append(self._mk(ts, sym, "PUT_WRITING", strike, opt, 65.0))
                elif opt == "CE" and "CALL_WRITING" in wanted:
                    fired.append(self._mk(ts, sym, "CALL_WRITING", strike, opt, 65.0))

            # PCR_EXTREME — symbol-level, once per snapshot.
            pcr = r.get("pcr")
            if (
                "PCR_EXTREME" in wanted
                and pcr is not None
                and sym not in pcr_seen
                and (pcr < PCR_EXTREME_LOW or pcr > PCR_EXTREME_HIGH)
            ):
                pcr_seen.add(sym)
                dist = (
                    PCR_EXTREME_LOW - pcr if pcr < PCR_EXTREME_LOW else pcr - PCR_EXTREME_HIGH
                )
                fired.append(
                    self._mk(ts, sym, "PCR_EXTREME", None, "",
                             min(100.0, 50.0 + dist * 100.0))
                )

            # advance carry-forward state AFTER detection (the spike must not dilute
            # its own baseline)
            state.oi_delta_sum[key] += abs(oi_delta)
            state.oi_delta_n[key] += 1
            if last_price:
                state.prev_price[key] = last_price
        return fired

    @staticmethod
    def _mk(ts, symbol, signal_type, strike, option_type, confidence) -> dict:
        return {
            "snapshot_time": ts,
            "symbol": symbol,
            "signal_type": signal_type,
            "strike": strike,
            "option_type": option_type,
            "confidence": round(float(confidence), 1),
        }

    # ── P&L attribution ──────────────────────────────────────────────────────────

    def _attribute(self, sig: dict, spot_series: dict[str, list[tuple]]) -> None:
        series = spot_series.get(sig["symbol"], [])
        t0 = sig["snapshot_time"]
        p0 = self._spot_at(series, t0)
        sig["price_at_signal"] = p0
        sig["pct_move_15min"] = self._pct(p0, self._spot_at(series, self._add(t0, 15)))
        sig["pct_move_30min"] = self._pct(p0, self._spot_at(series, self._add(t0, 30)))
        sig["pct_move_eod"] = self._pct(p0, series[-1][1] if series else None)
        move = sig["pct_move_15min"]
        if move is None or move == 0:
            sig["is_hit"] = None
        else:
            direction = _HIT_DIRECTION.get(sig["signal_type"], 1)
            sig["is_hit"] = (move > 0) == (direction > 0)

    @staticmethod
    def _add(ts, minutes):
        return ts + timedelta(minutes=minutes) if hasattr(ts, "hour") else ts

    @staticmethod
    def _spot_at(series: list[tuple], target):
        """Underlying price at the first snapshot at/after `target` (graceful None)."""
        if not series:
            return None
        for t, price in series:
            if t >= target:
                return price
        return series[-1][1]  # past the last snapshot → use EOD

    @staticmethod
    def _pct(p0, p1):
        if not p0 or p1 is None:
            return None
        return round((p1 - p0) / p0 * 100.0, 4)


# Re-export the date type for callers/tests that build fixtures.
__all__ = ["BacktestEngine", "date_cls"]
