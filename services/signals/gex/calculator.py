"""GEX Calculator — Gamma Exposure profile, flip detection, and percentile ranking."""
from __future__ import annotations

import pathlib
from dataclasses import dataclass, field

import yaml

_LOT_SIZES_PATH = pathlib.Path(__file__).parents[3] / "config" / "nse_lot_sizes.yml"


def _load_lot_sizes() -> dict[str, int]:
    with _LOT_SIZES_PATH.open() as f:
        raw = yaml.safe_load(f)
    return {k: int(v) for k, v in raw.items() if not isinstance(v, dict)}


LOT_SIZES: dict[str, int] = _load_lot_sizes()
_FALLBACK_LOT_SIZE = 100


@dataclass
class StrikeGEX:
    strike: float
    ce_gex: float
    pe_gex: float
    net_gex: float


@dataclass
class GEXProfile:
    symbol: str
    spot: float
    total_gex: float
    per_strike: list[StrikeGEX] = field(default_factory=list)
    gamma_flip_strike: float | None = None


class GEXCalculator:
    """Compute Gamma Exposure for a full option chain snapshot."""

    def __init__(self, ch_client=None, valkey_client=None):
        self._ch = ch_client
        self._valkey = valkey_client

    # ------------------------------------------------------------------
    # Core GEX computation
    # ------------------------------------------------------------------

    def compute_gex_profile(
        self, strikes: list[dict], spot: float, symbol: str
    ) -> GEXProfile:
        lot_size = LOT_SIZES.get(symbol, _FALLBACK_LOT_SIZE)
        per_strike: list[StrikeGEX] = []

        for s in strikes:
            ce_gamma = s.get("ce_gamma", 0.0) or 0.0
            pe_gamma = s.get("pe_gamma", 0.0) or 0.0
            ce_oi = s.get("ce_oi", 0) or 0
            pe_oi = s.get("pe_oi", 0) or 0

            ce_gex = ce_gamma * ce_oi * lot_size * spot ** 2 / 100
            pe_gex = pe_gamma * pe_oi * lot_size * spot ** 2 / 100
            net_gex = ce_gex - pe_gex

            per_strike.append(
                StrikeGEX(
                    strike=float(s["strike"]),
                    ce_gex=ce_gex,
                    pe_gex=pe_gex,
                    net_gex=net_gex,
                )
            )

        total_gex = sum(s.net_gex for s in per_strike)
        flip_strike = self.find_zero_crossing(per_strike)

        return GEXProfile(
            symbol=symbol,
            spot=spot,
            total_gex=total_gex,
            per_strike=per_strike,
            gamma_flip_strike=flip_strike,
        )

    def find_zero_crossing(self, per_strike: list[StrikeGEX]) -> float | None:
        """Return the interpolated strike price where cumulative GEX crosses zero."""
        if not per_strike:
            return None

        sorted_strikes = sorted(per_strike, key=lambda s: s.strike)
        cumulative = 0.0
        prev_cumulative = None
        prev_strike = None

        for s in sorted_strikes:
            cumulative += s.net_gex
            if prev_cumulative is not None and (prev_cumulative > 0) != (cumulative > 0):
                # Linear interpolation between prev_strike and current strike
                denom = abs(cumulative - prev_cumulative)
                if denom == 0:
                    return s.strike
                weight = abs(prev_cumulative) / denom
                return prev_strike + weight * (s.strike - prev_strike)  # type: ignore[operator]
            prev_cumulative = cumulative
            prev_strike = s.strike

        return None

    # ------------------------------------------------------------------
    # Flip detection (Valkey-backed)
    # ------------------------------------------------------------------

    def detect_gex_flip(self, symbol: str, new_gex: float) -> bool:
        """Return True if GEX has changed sign since the last snapshot."""
        if self._valkey is None:
            return False

        key = f"gex:prev:{symbol}"
        raw = self._valkey.get(key)
        prev_gex = float(raw) if raw is not None else 0.0
        self._valkey.set(key, str(new_gex))

        if prev_gex == 0.0:
            return False
        return (prev_gex > 0) != (new_gex > 0)

    # ------------------------------------------------------------------
    # Percentile ranking (ClickHouse-backed)
    # ------------------------------------------------------------------

    def compute_gex_percentile(self, symbol: str, current_gex: float) -> float:
        """Return 0–100 percentile rank of current_gex against 252-day history."""
        if self._ch is None:
            return 50.0

        query = (
            "SELECT gex_total FROM flow.gex_snapshots "
            "WHERE symbol = %(symbol)s "
            "  AND snapshot_time >= now() - INTERVAL 252 DAY "
            "ORDER BY snapshot_time"
        )
        try:
            result = self._ch.query(query, parameters={"symbol": symbol})
            rows = [r[0] for r in result.result_rows if r[0] is not None]
        except Exception:
            return 50.0

        if not rows:
            return 50.0

        rows_sorted = sorted(rows)
        n = len(rows_sorted)
        below = sum(1 for v in rows_sorted if v < current_gex)
        return (below / n) * 100.0

    def is_gex_extreme(self, percentile: float) -> bool:
        return percentile > 90.0 or percentile < 10.0
