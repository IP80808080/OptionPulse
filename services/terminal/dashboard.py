from __future__ import annotations

import json
import os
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

# Weekly BankNifty / Nifty expiry: Thursday 15:30 IST.
_EXPIRY_WEEKDAY = 3  # Thursday
_EXPIRY_H, _EXPIRY_M = 15, 30

# 'n' cycles the primary symbol through this ring.
SYMBOL_CYCLE = ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"]

# Live signal stream consumed by the founder terminal.
_LIVE_TOPIC = "flow.enriched"
_LIVE_GROUP = "founder-terminal-live"
_REDPANDA_BROKERS = os.getenv("REDPANDA_BROKERS", "localhost:9092")


def _gex_style(total_gex: float) -> str:
    """Positive GEX = suppressed vol (green); negative = explosive (red)."""
    return "green" if total_gex >= 0 else "red"


def _expiry_style(seconds_left: float) -> str:
    if seconds_left < 86_400:  # < 24h
        return "red"
    if seconds_left <= 3 * 86_400:  # 1–3 days
        return "yellow"
    return "green"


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
        # Live feed populated by the Redpanda consumer; when non-empty it takes
        # precedence over the ClickHouse query in render_signal_feed().
        self._live_feed: list[dict] = []
        # Toggle state driven by keyboard shortcuts.
        self._show_help = False
        self._show_history = False
        self._show_gex_heatmap = False
        self._running = True
        self._layout = self.build_layout()

    def build_layout(self) -> Layout:
        root = Layout(name="root")
        root.split_column(
            Layout(name="topbar", size=3),
            Layout(name="gex", size=3),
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
        countdown = self.render_expiry_countdown()

        t = Table.grid(expand=True)
        for _ in range(5):
            t.add_column(justify="center")
        t.add_row(
            f"[bold]NIFTY[/bold] {nifty:,.2f}",
            f"[bold]BANKNIFTY[/bold] {banknifty:,.2f}",
            f"[bold]VIX[/bold] [{vs}]{vix:.2f}[/{vs}]",
            f"[bold]PCR[/bold] [{ps}]{pcr:.2f}[/{ps}]",
            countdown,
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
        # Live Redpanda feed wins when populated (sub-second updates); otherwise
        # fall back to the ClickHouse snapshot query (cold-start / no consumer).
        if self._live_feed:
            return self._render_feed_table(self._live_feed[: self._signal_count])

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

        return self._render_feed_table(signals)

    def _render_feed_table(self, signals: list[dict]) -> Panel:
        t = Table(box=box.SIMPLE_HEAD, expand=True)
        t.add_column("Time", width=8)
        t.add_column("Type", width=22)
        t.add_column("Symbol", width=12)
        t.add_column("Conf", width=5, justify="right")
        t.add_column("Details")

        for sig in signals:
            ts = sig.get("ts")
            ts_str = ts.strftime("%H:%M:%S") if hasattr(ts, "strftime") else str(ts)[:8]
            sig_type = sig.get("type", "")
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

        title = "[bold]Live Signal Feed[/bold]"
        if self._live_feed:
            title += " [green]●live[/green]"
        return Panel(t, title=title)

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

    def render_gex_indicator(self) -> Panel:
        """GEX total + gamma flip level. Green = suppressed vol, red = explosive.

        Reads the spec key `gex:total:{symbol}` with a fallback to the key the
        P0.5 GEX engine actually persists (`gex:prev:{symbol}` — the last total
        GEX). The flip-level key (`gex:flip:{symbol}`) is not persisted by the
        engine yet, so it degrades gracefully to '—'.
        """
        raw_total = self._vget(f"gex:total:{self._symbol}") or self._vget(
            f"gex:prev:{self._symbol}"
        )
        raw_flip = self._vget(f"gex:flip:{self._symbol}")

        total = float(raw_total) if raw_total is not None else 0.0
        gs = _gex_style(total)
        flip_str = f"{float(raw_flip):,.0f}" if raw_flip is not None else "—"
        text = (
            f"[bold]GEX[/bold] [{gs}]{total:+,.0f}[/{gs}]  |  "
            f"[bold]Flip[/bold] {flip_str}  |  "
            f"[dim]{self._symbol}[/dim]"
        )
        return Panel(text, height=3, title="[bold]Gamma Exposure[/bold]")

    def render_expiry_countdown(self, now: datetime | None = None) -> str:
        """Time to the next weekly expiry (Thursday 15:30 IST). Injectable `now`
        keeps it deterministic in tests without freezegun (absent from the CI
        terminal image). Color: green > 3d, yellow 1–3d, red < 24h."""
        now = now or datetime.now(_IST)
        if now.tzinfo is None:
            now = now.replace(tzinfo=_IST)
        expiry = self._next_expiry(now)
        secs = (expiry - now).total_seconds()
        days = int(secs // 86_400)
        hours = int((secs % 86_400) // 3600)
        mins = int((secs % 3600) // 60)
        style = _expiry_style(secs)
        return f"Expiry: [{style}]{days}d {hours}h {mins}m[/{style}]"

    @staticmethod
    def _next_expiry(now: datetime) -> datetime:
        """Next Thursday 15:30 IST at or after `now`."""
        days_ahead = (_EXPIRY_WEEKDAY - now.weekday()) % 7
        candidate = (now + timedelta(days=days_ahead)).replace(
            hour=_EXPIRY_H, minute=_EXPIRY_M, second=0, microsecond=0
        )
        if candidate <= now:  # today's Thursday expiry already passed → next week
            candidate += timedelta(days=7)
        return candidate

    # ── live Redpanda consumer ───────────────────────────────────────────────────

    def _prepend_live_signal(self, event: dict) -> None:
        """Normalise a flow.enriched event and prepend it; trim to signal_count."""
        norm = {
            "ts": event.get("timestamp") or event.get("ts") or "",
            "type": event.get("signal_type") or event.get("type") or "",
            "symbol": event.get("symbol") or event.get("underlying_index") or "",
            "conf": event.get("confidence") or event.get("conf") or "",
            "payload": event.get("payload") or "",
        }
        self._live_feed.insert(0, norm)
        del self._live_feed[self._signal_count :]

    def _build_live_consumer(self):  # pragma: no cover - needs a live broker
        from aiokafka import AIOKafkaConsumer  # lazy: absent from the CI image

        return AIOKafkaConsumer(
            _LIVE_TOPIC,
            group_id=_LIVE_GROUP,
            bootstrap_servers=_REDPANDA_BROKERS,
            enable_auto_commit=True,
        )

    async def consume_live(self, consumer=None, live=None, max_messages=None) -> int:
        """Drain flow.enriched into the signal feed, updating the Live view as each
        message lands (refresh=True — no full re-render). `consumer`/`live`/`
        max_messages` are injectable so the loop is unit-testable without a broker."""
        owns = consumer is None
        if owns:
            consumer = self._build_live_consumer()
            await consumer.start()
        count = 0
        try:
            async for msg in consumer:
                value = msg.value
                event = value if isinstance(value, dict) else json.loads(value)
                self._prepend_live_signal(event)
                if live is not None:
                    self._layout["signal_feed"].update(self.render_signal_feed())
                    live.update(self._layout, refresh=True)
                count += 1
                if max_messages is not None and count >= max_messages:
                    break
        finally:
            if owns:
                await consumer.stop()
        return count

    # ── keyboard shortcuts ───────────────────────────────────────────────────────

    def cycle_symbol(self) -> str:
        """'n' — advance the primary symbol around SYMBOL_CYCLE."""
        try:
            idx = SYMBOL_CYCLE.index(self._symbol)
        except ValueError:
            idx = -1
        self._symbol = SYMBOL_CYCLE[(idx + 1) % len(SYMBOL_CYCLE)]
        return self._symbol

    def handle_key(self, key: str) -> str:
        """Dispatch a keypress to its action. Returns the action name (or '')."""
        if key == "q":
            self._running = False
            return "quit"
        if key == "r":
            self._update()
            return "refresh"
        if key == "n":
            self.cycle_symbol()
            return "cycle"
        if key == "s":
            self._show_history = not self._show_history
            return "history"
        if key == "g":
            self._show_gex_heatmap = not self._show_gex_heatmap
            return "gex_heatmap"
        if key == "b":
            return "backtest"  # backtest summary panel lands in FOUNDER.2
        if key == "f":
            return "filter"  # caller prompts for a signal-type filter
        if key == "?":
            self._show_help = not self._show_help
            return "help"
        return ""

    def render_help(self) -> Panel:
        t = Table.grid(padding=(0, 2))
        t.add_column(justify="right", style="bold cyan")
        t.add_column()
        for key, desc in (
            ("q", "graceful shutdown"),
            ("r", "force refresh all panels"),
            ("s", "toggle full signal history"),
            ("n", "cycle symbol (NIFTY→BANKNIFTY→FINNIFTY→MIDCPNIFTY)"),
            ("b", "backtest summary (FOUNDER.2)"),
            ("g", "toggle GEX heatmap"),
            ("f", "filter feed by signal type"),
            ("?", "this help panel"),
        ):
            t.add_row(key, desc)
        return Panel(t, title="[bold]Keyboard Shortcuts[/bold]")

    def _is_market_hours(self) -> bool:
        now_ist = datetime.now(_IST)
        market_open = now_ist.replace(hour=_MARKET_OPEN_H, minute=_MARKET_OPEN_M, second=0, microsecond=0)
        market_close = now_ist.replace(hour=_MARKET_CLOSE_H, minute=_MARKET_CLOSE_M, second=0, microsecond=0)
        return market_open <= now_ist <= market_close

    def _refresh_interval(self) -> int:
        return self.REFRESH_MARKET_HOURS if self._is_market_hours() else self.REFRESH_OUTSIDE_HOURS

    def _update(self) -> None:
        self._layout["topbar"].update(self.render_topbar())
        self._layout["gex"].update(self.render_gex_indicator())
        self._layout["oi_heatmap"].update(self.render_oi_heatmap())
        # 's' swaps the right pane between the live feed and the help panel.
        self._layout["signal_feed"].update(
            self.render_help() if self._show_help else self.render_signal_feed()
        )
        self._layout["bottombar"].update(self.render_bottombar())

    def run(self) -> None:  # pragma: no cover - infinite TTY loop
        with Live(self._layout, refresh_per_second=0.1, screen=True) as live:
            while self._running:
                self._update()
                live.update(self._layout)
                time.sleep(self._refresh_interval())
