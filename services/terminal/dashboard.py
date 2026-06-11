from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from rich import box
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.table import Table

_SIGNAL_COLORS: dict[str, str] = {
    "OI_VELOCITY": "red",
    "GEX_FLIP": "magenta",
    "INDIA_VIX_SPIKE": "bright_red",
    "PCR_EXTREME": "yellow",
    "BLOCK_DEAL": "cyan",
    "FII_CAPITULATION": "bright_red",
}
_DEFAULT_SIGNAL_COLOR = "white"

_MARKET_OPEN_H, _MARKET_OPEN_M = 9, 15
_MARKET_CLOSE_H, _MARKET_CLOSE_M = 15, 30

_IST = timezone(timedelta(hours=5, minutes=30))


def _vix_style(vix: float) -> str:
    if vix > 20:
        return "red"
    if vix >= 15:
        return "yellow"
    return "green"


def _pcr_style(pcr: float) -> str:
    if pcr < 0.7:
        return "red"
    if pcr > 1.3:
        return "green"
    return "white"


def _ce_delta_style(delta: float) -> str:
    return "on bright_red" if delta > 0 else ""


def _pe_delta_style(delta: float) -> str:
    return "on bright_green" if delta > 0 else ""


def _net_style(net: float) -> str:
    return "green" if net >= 0 else "red"


def _days_to_next_thursday(now_utc: datetime) -> str:
    weekday = now_utc.weekday()  # 0=Mon, 3=Thu
    days = (3 - weekday) % 7 or 7
    expiry_dt = now_utc + timedelta(days=days)
    hours = int((expiry_dt - now_utc).total_seconds() // 3600)
    return f"{days}d {hours % 24}h"


class FounderDashboard:
    REFRESH_MARKET_HOURS = 30
    REFRESH_OUTSIDE_HOURS = 300

    def __init__(
        self,
        primary_symbol: str = "NIFTY",
        signal_count: int = 20,
        valkey_client=None,
        ch_client=None,
    ) -> None:
        self._symbol = primary_symbol
        self._signal_count = signal_count
        self._valkey = valkey_client
        self._ch = ch_client
        self._layout = self.build_layout()

    def build_layout(self) -> Layout:
        root = Layout(name="root")
        root.split_column(
            Layout(name="topbar", size=3),
            Layout(name="main"),
            Layout(name="bottombar", size=3),
        )
        root["main"].split_row(
            Layout(name="oi_heatmap", ratio=2),
            Layout(name="signal_feed", ratio=3),
        )
        return root

    def _vget(self, key: str) -> str | None:
        if self._valkey is None:
            return None
        try:
            val = self._valkey.get(key)
            if val is None:
                return None
            return val.decode() if isinstance(val, bytes) else str(val)
        except Exception:
            return None

    def render_topbar(self) -> Panel:
        nifty = float(self._vget("live:spot:NIFTY") or 0)
        banknifty = float(self._vget("live:spot:BANKNIFTY") or 0)
        vix = float(self._vget("live:vix") or 0)
        pcr = float(self._vget(f"live:pcr:{self._symbol}") or 0)

        vs = _vix_style(vix)
        ps = _pcr_style(pcr)
        dte = _days_to_next_thursday(datetime.now(timezone.utc))

        t = Table.grid(expand=True)
        for _ in range(5):
            t.add_column(justify="center")
        t.add_row(
            f"[bold]NIFTY[/bold] {nifty:,.2f}",
            f"[bold]BANKNIFTY[/bold] {banknifty:,.2f}",
            f"[bold]VIX[/bold] [{vs}]{vix:.2f}[/{vs}]",
            f"[bold]PCR[/bold] [{ps}]{pcr:.2f}[/{ps}]",
            f"Expiry in [bold]{dte}[/bold]",
        )
        return Panel(t, title="[bold cyan]OptionPulse Founder Terminal[/bold cyan]", height=3)

    def render_oi_heatmap(self, symbol: str | None = None) -> Panel:
        sym = symbol or self._symbol
        rows: list[dict] = []
        if self._ch is not None:
            try:
                result = self._ch.query(
                    "SELECT strike, ce_oi, ce_oi_delta, pe_oi, pe_oi_delta "
                    "FROM flow.oi_snapshots "
                    f"WHERE symbol = '{sym}' "
                    "ORDER BY snapshot_time DESC LIMIT 100"
                )
                raw = result.result_rows if hasattr(result, "result_rows") else list(result)
                rows = [
                    {"strike": r[0], "ce_oi": r[1], "ce_delta": r[2], "pe_oi": r[3], "pe_delta": r[4]}
                    for r in raw
                ]
            except Exception:
                pass

        rows.sort(key=lambda r: -max(abs(r.get("ce_delta", 0)), abs(r.get("pe_delta", 0))))
        rows = rows[:12]

        spot = float(self._vget(f"live:spot:{sym}") or 0)
        atm = min(rows, key=lambda r: abs(r["strike"] - spot))["strike"] if rows and spot else None

        t = Table(box=box.SIMPLE_HEAD, expand=True)
        t.add_column("Strike", justify="right")
        t.add_column("CE OI", justify="right")
        t.add_column("CE Δ", justify="right")
        t.add_column("PE OI", justify="right")
        t.add_column("PE Δ", justify="right")

        for row in rows:
            strike = row["strike"]
            ce_delta = row.get("ce_delta", 0)
            pe_delta = row.get("pe_delta", 0)
            cs = _ce_delta_style(ce_delta)
            ps = _pe_delta_style(pe_delta)
            strike_str = f"[bold underline]{strike:,.0f}[/bold underline]" if strike == atm else f"{strike:,.0f}"
            ce_d_str = f"[{cs}]{ce_delta:+,.0f}[/{cs}]" if cs else f"{ce_delta:+,.0f}"
            pe_d_str = f"[{ps}]{pe_delta:+,.0f}[/{ps}]" if ps else f"{pe_delta:+,.0f}"
            t.add_row(strike_str, f"{row.get('ce_oi', 0):,.0f}", ce_d_str, f"{row.get('pe_oi', 0):,.0f}", pe_d_str)

        return Panel(t, title=f"[bold]OI Heatmap — {sym}[/bold]")

    def render_signal_feed(self) -> Panel:
        signals: list[dict] = []
        if self._ch is not None:
            try:
                result = self._ch.query(
                    "SELECT timestamp, signal_type, symbol, confidence, payload "
                    "FROM flow.events "
                    "WHERE tier_min = 0 "
                    "ORDER BY timestamp DESC "
                    f"LIMIT {self._signal_count}"
                )
                raw = result.result_rows if hasattr(result, "result_rows") else list(result)
                signals = [
                    {"ts": r[0], "type": r[1], "symbol": r[2], "conf": r[3], "payload": r[4]}
                    for r in raw
                ]
            except Exception:
                pass

        t = Table(box=box.SIMPLE_HEAD, expand=True)
        t.add_column("Time", width=8)
        t.add_column("Type", width=22)
        t.add_column("Symbol", width=12)
        t.add_column("Conf", width=5, justify="right")
        t.add_column("Details")

        for sig in signals:
            ts = sig["ts"]
            ts_str = ts.strftime("%H:%M:%S") if hasattr(ts, "strftime") else str(ts)[:8]
            sig_type = sig["type"]
            color = _SIGNAL_COLORS.get(sig_type, _DEFAULT_SIGNAL_COLOR)
            payload = sig.get("payload") or ""
            if isinstance(payload, dict):
                payload = " ".join(f"{k}={v}" for k, v in list(payload.items())[:3])
            t.add_row(
                ts_str,
                f"[{color}]{sig_type}[/{color}]",
                sig.get("symbol", ""),
                str(sig.get("conf", "")),
                str(payload)[:60],
            )

        return Panel(t, title="[bold]Live Signal Feed[/bold]")

    def render_bottombar(self) -> Panel:
        fii_net, dii_net, status = 0.0, 0.0, "UNKNOWN"
        if self._ch is not None:
            try:
                result = self._ch.query(
                    "SELECT fii_net_crores, dii_net_crores, market_status "
                    "FROM flow.fii_dii_daily "
                    "ORDER BY trade_date DESC LIMIT 1"
                )
                raw = result.result_rows if hasattr(result, "result_rows") else list(result)
                if raw:
                    fii_net, dii_net, status = float(raw[0][0]), float(raw[0][1]), raw[0][2]
            except Exception:
                pass

        fs = _net_style(fii_net)
        ds = _net_style(dii_net)
        text = (
            f"FII: [{fs}]₹{fii_net:+,.0f}Cr[/{fs}]  |  "
            f"DII: [{ds}]₹{dii_net:+,.0f}Cr[/{ds}]  |  "
            f"Mkt: {status}"
        )
        return Panel(text, height=3)

    def _is_market_hours(self) -> bool:
        now_ist = datetime.now(_IST)
        market_open = now_ist.replace(hour=_MARKET_OPEN_H, minute=_MARKET_OPEN_M, second=0, microsecond=0)
        market_close = now_ist.replace(hour=_MARKET_CLOSE_H, minute=_MARKET_CLOSE_M, second=0, microsecond=0)
        return market_open <= now_ist <= market_close

    def _refresh_interval(self) -> int:
        return self.REFRESH_MARKET_HOURS if self._is_market_hours() else self.REFRESH_OUTSIDE_HOURS

    def _update(self) -> None:
        self._layout["topbar"].update(self.render_topbar())
        self._layout["oi_heatmap"].update(self.render_oi_heatmap())
        self._layout["signal_feed"].update(self.render_signal_feed())
        self._layout["bottombar"].update(self.render_bottombar())

    def run(self) -> None:
        with Live(self._layout, refresh_per_second=0.1, screen=True) as live:
            while True:
                self._update()
                live.update(self._layout)
                time.sleep(self._refresh_interval())
