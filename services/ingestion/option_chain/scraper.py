"""
OptionChainScraper — NSE option chain poller.

Polls NSE hidden API every 3 minutes during market hours for NIFTY, BANKNIFTY,
and top-20 stock F&O. Computes per-snapshot PCR, max pain, ATM IV, and GEX.
Stores rows in flow.oi_snapshots. Emits OI_VELOCITY signals to Redpanda when
the rate threshold is exceeded.

Rate-of-change heartbeat for the entire signal engine.
"""

from __future__ import annotations

import asyncio
import logging
import math
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

try:
    import yaml  # type: ignore[import]
except ImportError:
    yaml = None  # type: ignore[assignment]

try:
    from zoneinfo import ZoneInfo  # type: ignore[import]
except ImportError:
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore[import,no-redef]
    except ImportError:
        ZoneInfo = None  # type: ignore[assignment]

if TYPE_CHECKING:
    from services.ingestion.market_data.adapters.nse_hidden import NSEHiddenAdapter

log = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata") if ZoneInfo else None
MARKET_OPEN = time(9, 15)
MARKET_CLOSE = time(15, 30)
POLL_INTERVAL_SECONDS = 180

INDEX_SYMBOLS: list[str] = ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"]
STOCK_FO_SYMBOLS: list[str] = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "SBIN", "AXISBANK",
    "BAJFINANCE", "HINDUNILVR", "LT", "KOTAKBANK", "ITC", "ASIANPAINT",
    "MARUTI", "SUNPHARMA", "TITAN", "WIPRO", "NTPC", "ULTRACEMCO", "TATASTEEL",
]

# Index OI velocity threshold: 100K lots/min signals institutional urgency
# Stock threshold: 10K lots/min (smaller lot sizes, lower absolute OI)
_INDEX_VELOCITY_THRESHOLD = 100_000
_STOCK_VELOCITY_THRESHOLD = 10_000

# Risk-free rate for B-S gamma — India repo rate ~6.5%
_RFR = 0.065

_CONFIG_DIR = Path(__file__).parent.parent.parent.parent / "config"


def _load_lot_sizes() -> dict[str, int]:
    path = _CONFIG_DIR / "nse_lot_sizes.yml"
    if yaml and path.exists():
        try:
            raw = yaml.safe_load(path.read_text())
            return {k: int(v) for k, v in raw.items() if isinstance(v, (int, float))}
        except Exception as exc:
            log.warning("Failed to load nse_lot_sizes.yml: %s", exc)
    return {
        "NIFTY": 75, "BANKNIFTY": 30, "FINNIFTY": 65, "MIDCPNIFTY": 120,
        "RELIANCE": 250, "TCS": 150, "HDFCBANK": 550, "INFY": 400,
        "ICICIBANK": 700, "SBIN": 1500, "BAJFINANCE": 125, "HINDUNILVR": 300,
        "ITC": 1600, "KOTAKBANK": 400, "LT": 150, "ASIANPAINT": 200,
        "AXISBANK": 625, "MARUTI": 100, "SUNPHARMA": 350, "TITAN": 175,
        "WIPRO": 1500, "NTPC": 3000, "ULTRACEMCO": 50, "TATASTEEL": 550,
    }


def _load_holidays() -> set[date]:
    path = _CONFIG_DIR / "nse_holidays.yml"
    if yaml and path.exists():
        try:
            raw = yaml.safe_load(path.read_text())
            holidays: set[date] = set()
            for v in raw.values():
                if isinstance(v, list):
                    for d in v:
                        try:
                            holidays.add(date.fromisoformat(str(d)))
                        except ValueError:
                            pass
            return holidays
        except Exception as exc:
            log.warning("Failed to load nse_holidays.yml: %s", exc)
    return set()


NSE_LOT_SIZES: dict[str, int] = _load_lot_sizes()
_NSE_HOLIDAYS: set[date] = _load_holidays()


def _next_weekly_expiry(ref: date) -> date:
    """Next Thursday (weekly expiry for NIFTY/BANKNIFTY)."""
    days_ahead = (3 - ref.weekday()) % 7
    return ref + timedelta(days=days_ahead if days_ahead > 0 else 7)


def _days_to_next_expiry(symbol: str) -> int:
    today = datetime.now(IST).date() if IST else date.today()
    if symbol in ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"):
        expiry = _next_weekly_expiry(today)
    else:
        # Use last Thursday of current month (monthly expiry approximation)
        last_day = today.replace(day=28) + timedelta(days=4)
        last_day = last_day.replace(day=1) - timedelta(days=1)
        days_back = (last_day.weekday() - 3) % 7
        expiry = last_day - timedelta(days=days_back)
    delta = (expiry - today).days
    return max(delta, 1)


def _bs_gamma(spot: float, strike: float, iv_pct: float, days_to_expiry: int) -> float:
    """
    Black-Scholes gamma using only the math stdlib.

    iv_pct: annualized IV in percent (e.g. 15.0 → 0.15 sigma).
    Returns gamma per rupee move squared.
    """
    if iv_pct <= 0.0 or days_to_expiry <= 0 or spot <= 0.0 or strike <= 0.0:
        return 0.0
    sigma = iv_pct / 100.0
    T = days_to_expiry / 365.0
    sqrt_T = math.sqrt(T)
    try:
        d1 = (math.log(spot / strike) + (_RFR + 0.5 * sigma * sigma) * T) / (sigma * sqrt_T)
    except (ZeroDivisionError, ValueError):
        return 0.0
    # N'(d1) = standard normal PDF
    nd1 = math.exp(-0.5 * d1 * d1) / math.sqrt(2.0 * math.pi)
    denom = spot * sigma * sqrt_T
    return nd1 / denom if denom > 0.0 else 0.0


def _bs_delta(spot: float, strike: float, iv_pct: float, days_to_expiry: int,
              is_call: bool) -> float:
    """Approximate Black-Scholes delta using math.erf (normal CDF approximation)."""
    if iv_pct <= 0.0 or days_to_expiry <= 0 or spot <= 0.0 or strike <= 0.0:
        return 0.5 if is_call else -0.5
    sigma = iv_pct / 100.0
    T = days_to_expiry / 365.0
    sqrt_T = math.sqrt(T)
    try:
        d1 = (math.log(spot / strike) + (_RFR + 0.5 * sigma * sigma) * T) / (sigma * sqrt_T)
    except (ZeroDivisionError, ValueError):
        return 0.5 if is_call else -0.5
    # Normal CDF via math.erf
    nd1 = 0.5 * (1.0 + math.erf(d1 / math.sqrt(2.0)))
    return nd1 if is_call else nd1 - 1.0


class OptionChainScraper:
    """
    Polls NSE option chain every 3 minutes during market hours.
    Writes rows to flow.oi_snapshots and emits OI_VELOCITY signals.
    """

    def __init__(
        self,
        nse_adapter: "NSEHiddenAdapter | None" = None,
        ch_client: object = None,
        kafka_producer: object = None,
        signal_emitter: object = None,
    ) -> None:
        self._nse = nse_adapter
        self._ch = ch_client
        self._kafka = kafka_producer
        self._emitter = signal_emitter
        self._prev_snapshots: dict[str, dict] = {}

    def is_market_open(self) -> bool:
        if IST is None:
            return False
        now = datetime.now(IST)
        if now.weekday() >= 5:
            return False
        if now.date() in _NSE_HOLIDAYS:
            return False
        t = now.time()
        return MARKET_OPEN <= t <= MARKET_CLOSE

    # ── Parse ────────────────────────────────────────────────────────────────

    def parse_option_chain(self, raw: dict) -> dict:
        """
        Accept the nse_hidden output dict and enrich each strike with
        computed gamma, delta, and a flat strike_data record.

        raw keys: symbol, timestamp, underlying_value, strikes (list of CE/PE dicts)
        """
        symbol = raw.get("symbol", "")
        underlying = float(raw.get("underlying_value", 0))
        days = _days_to_next_expiry(symbol)
        expiry = _next_weekly_expiry(
            datetime.now(IST).date() if IST else date.today()
        ) if symbol in INDEX_SYMBOLS else date.today() + timedelta(days=days)

        strikes_out: list[dict] = []
        for s in raw.get("strikes", []):
            strike = float(s.get("strike", 0))
            ce = s.get("CE", {})
            pe = s.get("PE", {})
            ce_iv = float(ce.get("iv", 0) or 0)
            pe_iv = float(pe.get("iv", 0) or 0)
            ce_gamma = _bs_gamma(underlying, strike, ce_iv, days)
            pe_gamma = _bs_gamma(underlying, strike, pe_iv, days)
            ce_delta = _bs_delta(underlying, strike, ce_iv, days, is_call=True)
            pe_delta = _bs_delta(underlying, strike, pe_iv, days, is_call=False)
            strikes_out.append({
                "strike": strike,
                "expiry_date": expiry,
                "ce_oi": int(ce.get("oi", 0)),
                "pe_oi": int(pe.get("oi", 0)),
                "ce_volume": int(ce.get("volume", 0)),
                "pe_volume": int(pe.get("volume", 0)),
                "ce_iv": ce_iv,
                "pe_iv": pe_iv,
                "ce_price": float(ce.get("last_price", 0)),
                "pe_price": float(pe.get("last_price", 0)),
                "ce_delta": ce_delta,
                "pe_delta": pe_delta,
                "ce_gamma": ce_gamma,
                "pe_gamma": pe_gamma,
            })

        ts_str = raw.get("timestamp", "")
        try:
            ts = datetime.strptime(ts_str, "%d-%b-%Y %H:%M:%S")
        except (ValueError, TypeError):
            ts = datetime.now(IST) if IST else datetime.utcnow()

        return {
            "symbol": symbol,
            "timestamp": ts,
            "underlying_value": underlying,
            "strikes": strikes_out,
            "expiry_dates": [expiry.isoformat()],
        }

    # ── Metrics ──────────────────────────────────────────────────────────────

    def compute_snapshot_metrics(self, symbol: str, parsed: dict) -> dict:
        strikes = parsed["strikes"]
        underlying = parsed["underlying_value"]

        total_ce_oi = sum(s["ce_oi"] for s in strikes)
        total_pe_oi = sum(s["pe_oi"] for s in strikes)
        pcr = total_pe_oi / total_ce_oi if total_ce_oi > 0 else 0.0

        max_pain = self._compute_max_pain(strikes, underlying)

        atm = min(strikes, key=lambda s: abs(s["strike"] - underlying)) if strikes else {}
        iv_atm = ((atm.get("ce_iv", 0) + atm.get("pe_iv", 0)) / 2) if atm else 0.0

        gex_total = self._compute_gex(strikes, underlying, symbol)

        return {
            "symbol": symbol,
            "timestamp": parsed["timestamp"],
            "underlying_value": underlying,
            "pcr": pcr,
            "max_pain": max_pain,
            "iv_atm": iv_atm,
            "gex_total": gex_total,
            "strikes": strikes,
        }

    @staticmethod
    def _compute_max_pain(strikes: list[dict], spot: float) -> float:
        """
        Max pain: strike that minimizes total option seller loss.

        For each potential expiry strike P, seller loss =
          CE seller: sum(max(0, K - P) * ce_oi[K]) for K > P
          PE seller: sum(max(0, P - K) * pe_oi[K]) for K < P
        Returns P with minimum total loss.
        """
        if not strikes:
            return spot

        candidates = [s["strike"] for s in strikes]
        oi_map = {s["strike"]: (s["ce_oi"], s["pe_oi"]) for s in strikes}
        min_loss = float("inf")
        max_pain_strike = candidates[0]

        for P in candidates:
            ce_loss = sum(
                (K - P) * ce_oi
                for K, (ce_oi, _) in oi_map.items()
                if K > P
            )
            pe_loss = sum(
                (P - K) * pe_oi
                for K, (_, pe_oi) in oi_map.items()
                if K < P
            )
            total = ce_loss + pe_loss
            if total < min_loss:
                min_loss = total
                max_pain_strike = P

        return float(max_pain_strike)

    @staticmethod
    def _compute_gex(strikes: list[dict], spot: float, symbol: str) -> float:
        """
        Gamma Exposure: sum of (ce_gamma * ce_oi - pe_gamma * pe_oi) * lot_size * spot^2 / 100.

        Positive = dealers net long gamma (suppresses volatility).
        Negative = dealers net short gamma (amplifies moves).
        """
        lot_size = NSE_LOT_SIZES.get(symbol, 75)
        gex = 0.0
        for s in strikes:
            ce_contrib = s["ce_gamma"] * s["ce_oi"] * lot_size * spot * spot / 100.0
            pe_contrib = s["pe_gamma"] * s["pe_oi"] * lot_size * spot * spot / 100.0
            gex += ce_contrib - pe_contrib
        return gex

    # ── Storage ──────────────────────────────────────────────────────────────

    def store_snapshot(self, snapshot: dict) -> None:
        if not self._ch:
            return
        rows = []
        for s in snapshot["strikes"]:
            for option_type, oi_key, vol_key, price_key, iv_key in (
                ("CE", "ce_oi", "ce_volume", "ce_price", "ce_iv"),
                ("PE", "pe_oi", "pe_volume", "pe_price", "pe_iv"),
            ):
                rows.append({
                    "snapshot_time": snapshot["timestamp"],
                    "symbol": snapshot["symbol"],
                    "expiry_date": s["expiry_date"],
                    "strike": s["strike"],
                    "option_type": option_type,
                    "oi": s[oi_key],
                    "oi_prev": 0,
                    "oi_delta": 0,
                    "oi_delta_rate": 0.0,
                    "volume": s[vol_key],
                    "last_price": s[price_key],
                    "iv": s[iv_key] or None,
                    "pcr": snapshot["pcr"],
                    "underlying_price": snapshot["underlying_value"],
                    "max_pain": snapshot["max_pain"],
                    "gex_total": snapshot["gex_total"],
                })
        try:
            self._ch.insert("flow.oi_snapshots", rows, column_names=list(rows[0].keys()))  # type: ignore[union-attr]
        except Exception as exc:
            log.error("ClickHouse insert flow.oi_snapshots failed: %s", exc)

    # ── Velocity signal ──────────────────────────────────────────────────────

    def check_velocity_signal(self, symbol: str, snapshot: dict) -> None:
        prev = self._prev_snapshots.get(symbol)
        self._prev_snapshots[symbol] = snapshot
        if prev is None:
            return

        elapsed_secs = (snapshot["timestamp"] - prev["timestamp"]).total_seconds()
        if elapsed_secs <= 0:
            return
        elapsed_min = elapsed_secs / 60.0

        threshold = (
            _INDEX_VELOCITY_THRESHOLD
            if symbol in INDEX_SYMBOLS
            else _STOCK_VELOCITY_THRESHOLD
        )

        prev_map = {s["strike"]: s for s in prev["strikes"]}
        for s in snapshot["strikes"]:
            strike = s["strike"]
            prev_s = prev_map.get(strike)
            if prev_s is None:
                continue
            for option_type, oi_key in (("CE", "ce_oi"), ("PE", "pe_oi")):
                delta = s[oi_key] - prev_s[oi_key]
                if delta <= 0:
                    continue
                velocity = delta / elapsed_min
                if velocity >= threshold:
                    if self._emitter:
                        self._emitter.emit_oi_velocity(  # type: ignore[union-attr]
                            symbol, strike, option_type, velocity, elapsed_min, snapshot
                        )
                    else:
                        log.info(
                            "OI_VELOCITY: %s %s %s velocity=%.0f lots/min",
                            symbol, strike, option_type, velocity,
                        )

    # ── Poll loop ────────────────────────────────────────────────────────────

    async def poll_symbol(self, symbol: str, sem: asyncio.Semaphore) -> None:
        async with sem:
            if not self._nse:
                return
            try:
                raw = await self._nse.option_chain(symbol)
                if not raw:
                    return
                parsed = self.parse_option_chain(raw)
                snapshot = self.compute_snapshot_metrics(symbol, parsed)
                self.store_snapshot(snapshot)
                self.check_velocity_signal(symbol, snapshot)

                # Emit PCR and max pain signals if emitter wired
                if self._emitter:
                    if snapshot["pcr"] > 0:
                        self._emitter.emit_pcr_extreme(symbol, snapshot["pcr"], snapshot)  # type: ignore[union-attr]
                    divergence = abs(snapshot["underlying_value"] - snapshot["max_pain"])
                    nifty_threshold = 200 if symbol == "NIFTY" else 300
                    if divergence >= nifty_threshold:
                        self._emitter.emit_max_pain_divergence(  # type: ignore[union-attr]
                            symbol, snapshot["max_pain"], snapshot["underlying_value"], snapshot
                        )
            except Exception as exc:
                log.error("poll_symbol %s failed: %s", symbol, exc)

    async def poll_all_symbols(self) -> None:
        sem = asyncio.Semaphore(3)
        symbols = INDEX_SYMBOLS + STOCK_FO_SYMBOLS
        await asyncio.gather(*[self.poll_symbol(s, sem) for s in symbols])

    def run(self) -> None:
        try:
            from apscheduler.schedulers.blocking import (
                BlockingScheduler,  # type: ignore[import]
            )
            from apscheduler.triggers.interval import (
                IntervalTrigger,  # type: ignore[import]
            )
        except ImportError:
            log.error("apscheduler not installed — cannot start scheduler")
            return

        scheduler = BlockingScheduler()

        def _tick() -> None:
            if self.is_market_open():
                asyncio.run(self.poll_all_symbols())
            else:
                log.debug("Market closed, skipping scrape")

        scheduler.add_job(_tick, IntervalTrigger(seconds=POLL_INTERVAL_SECONDS))
        log.info("OptionChainScraper starting — poll every %ds", POLL_INTERVAL_SECONDS)
        scheduler.start()
