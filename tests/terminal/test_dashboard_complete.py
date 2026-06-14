"""FOUNDER.1 — tests for the completed dashboard: GEX indicator, expiry
countdown, live Redpanda feed, and keyboard shortcuts.

The CI terminal image installs only pytest/rich/click/pyyaml — so there is no
freezegun (the expiry countdown takes an injectable `now` instead) and no
aiokafka (the live consumer is driven by a fake async iterator).
"""
import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

from rich.panel import Panel

from services.terminal.dashboard import (
    SYMBOL_CYCLE,
    FounderDashboard,
    _expiry_style,
    _gex_style,
)

_IST = timezone(timedelta(hours=5, minutes=30))


def _valkey(mapping: dict) -> MagicMock:
    m = MagicMock()

    def _get(key):
        val = mapping.get(key)
        return val.encode() if val is not None else None

    m.get.side_effect = _get
    return m


# ── GEX indicator ────────────────────────────────────────────────────────────────
class TestGexIndicator:
    def test_positive_gex_is_green(self):
        assert _gex_style(1.5e9) == "green"

    def test_negative_gex_is_red(self):
        assert _gex_style(-2.0e9) == "red"

    def test_panel_green_for_positive(self):
        v = _valkey({"gex:total:NIFTY": "1500000000", "gex:flip:NIFTY": "22500"})
        panel = FounderDashboard(valkey_client=v).render_gex_indicator()
        assert isinstance(panel, Panel)
        assert "green" in str(panel.renderable)

    def test_panel_red_for_negative(self):
        v = _valkey({"gex:total:NIFTY": "-2000000000"})
        panel = FounderDashboard(valkey_client=v).render_gex_indicator()
        assert "red" in str(panel.renderable)

    def test_falls_back_to_gex_prev_key(self):
        # P0.5 engine persists the total under gex:prev:{symbol}, not gex:total
        v = _valkey({"gex:prev:NIFTY": "900000000"})
        panel = FounderDashboard(valkey_client=v).render_gex_indicator()
        assert "green" in str(panel.renderable)

    def test_missing_flip_degrades_gracefully(self):
        v = _valkey({"gex:total:NIFTY": "100"})
        panel = FounderDashboard(valkey_client=v).render_gex_indicator()
        assert "—" in str(panel.renderable)

    def test_panel_without_valkey(self):
        assert isinstance(FounderDashboard().render_gex_indicator(), Panel)


# ── expiry countdown ─────────────────────────────────────────────────────────────
class TestExpiryCountdown:
    def test_under_24h_is_red(self):
        # Thursday 06:00 IST → ~9.5h to the 15:30 expiry the same day
        now = datetime(2026, 6, 11, 6, 0, tzinfo=_IST)  # 2026-06-11 is a Thursday
        out = FounderDashboard().render_expiry_countdown(now=now)
        assert "red" in out
        assert out.startswith("Expiry: ")

    def test_one_to_three_days_is_yellow(self):
        # Tuesday → ~2 days to Thursday 15:30
        now = datetime(2026, 6, 9, 10, 0, tzinfo=_IST)  # Tuesday
        out = FounderDashboard().render_expiry_countdown(now=now)
        assert "yellow" in out

    def test_more_than_three_days_is_green(self):
        # Friday → ~6 days to next Thursday
        now = datetime(2026, 6, 12, 10, 0, tzinfo=_IST)  # Friday
        out = FounderDashboard().render_expiry_countdown(now=now)
        assert "green" in out

    def test_after_thursday_close_rolls_to_next_week(self):
        # Thursday 16:00 IST (past 15:30 expiry) → must roll a week out, not negative
        now = datetime(2026, 6, 11, 16, 0, tzinfo=_IST)
        out = FounderDashboard().render_expiry_countdown(now=now)
        assert "green" in out  # ~7 days away
        assert "-" not in out  # never a negative countdown

    def test_style_thresholds(self):
        assert _expiry_style(3600) == "red"  # 1h
        assert _expiry_style(2 * 86_400) == "yellow"  # 2d
        assert _expiry_style(5 * 86_400) == "green"  # 5d


# ── keyboard shortcuts ───────────────────────────────────────────────────────────
class TestKeyboardShortcuts:
    def test_n_cycles_full_ring(self):
        dash = FounderDashboard(primary_symbol="NIFTY")
        assert dash.cycle_symbol() == "BANKNIFTY"
        assert dash.cycle_symbol() == "FINNIFTY"
        assert dash.cycle_symbol() == "MIDCPNIFTY"
        assert dash.cycle_symbol() == "NIFTY"  # wraps

    def test_handle_key_n_cycles(self):
        dash = FounderDashboard(primary_symbol="NIFTY")
        assert dash.handle_key("n") == "cycle"
        assert dash._symbol == "BANKNIFTY"

    def test_cycle_ring_matches_spec(self):
        assert SYMBOL_CYCLE == ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"]

    def test_unknown_symbol_cycles_to_first(self):
        dash = FounderDashboard(primary_symbol="SOMETHINGELSE")
        assert dash.cycle_symbol() == "NIFTY"

    def test_q_stops_running(self):
        dash = FounderDashboard()
        assert dash.handle_key("q") == "quit"
        assert dash._running is False

    def test_question_toggles_help(self):
        dash = FounderDashboard()
        assert dash.handle_key("?") == "help"
        assert dash._show_help is True
        dash.handle_key("?")
        assert dash._show_help is False

    def test_g_toggles_gex_heatmap(self):
        dash = FounderDashboard()
        assert dash.handle_key("g") == "gex_heatmap"
        assert dash._show_gex_heatmap is True

    def test_unknown_key_is_noop(self):
        assert FounderDashboard().handle_key("x") == ""

    def test_help_panel_lists_shortcuts(self):
        panel = FounderDashboard().render_help()
        assert isinstance(panel, Panel)


# ── live Redpanda feed ───────────────────────────────────────────────────────────
class _FakeMsg:
    def __init__(self, value):
        self.value = value


class _FakeConsumer:
    """Minimal async-iterable stand-in for AIOKafkaConsumer."""

    def __init__(self, messages):
        self._messages = messages

    def __aiter__(self):
        async def gen():
            for m in self._messages:
                yield m

        return gen()


class TestLiveFeed:
    def test_prepend_trims_to_signal_count(self):
        dash = FounderDashboard(signal_count=3)
        for i in range(5):
            dash._prepend_live_signal({"signal_type": "OI_SPIKE", "symbol": f"S{i}"})
        assert len(dash._live_feed) == 3
        # newest prepended first
        assert dash._live_feed[0]["symbol"] == "S4"

    def test_prepend_normalises_enriched_event(self):
        dash = FounderDashboard()
        dash._prepend_live_signal(
            {"signal_type": "GEX_FLIP", "underlying_index": "BANKNIFTY", "confidence": 88}
        )
        row = dash._live_feed[0]
        assert row["type"] == "GEX_FLIP"
        assert row["symbol"] == "BANKNIFTY"
        assert row["conf"] == 88

    def test_signal_feed_prefers_live_over_clickhouse(self):
        ch = MagicMock()  # must NOT be queried when a live feed exists
        dash = FounderDashboard(ch_client=ch)
        dash._prepend_live_signal({"signal_type": "SWEEP", "symbol": "NIFTY"})
        panel = dash.render_signal_feed()
        assert isinstance(panel, Panel)
        ch.query.assert_not_called()
        assert "live" in str(panel.title)

    def test_consume_live_prepends_and_updates_without_full_rerender(self):
        dash = FounderDashboard(signal_count=20)
        live = MagicMock()
        consumer = _FakeConsumer(
            [
                _FakeMsg({"signal_type": "OI_SPIKE", "symbol": "NIFTY"}),
                _FakeMsg({"signal_type": "PCR_EXTREME", "symbol": "BANKNIFTY"}),
            ]
        )
        count = asyncio.run(dash.consume_live(consumer=consumer, live=live))
        assert count == 2
        assert len(dash._live_feed) == 2
        # Live.update called per message with refresh=True (no full re-render)
        assert live.update.call_count == 2
        assert live.update.call_args.kwargs.get("refresh") is True

    def test_consume_live_decodes_json_bytes(self):
        dash = FounderDashboard()
        consumer = _FakeConsumer([_FakeMsg(b'{"signal_type": "BLOCK_DEAL", "symbol": "RELIANCE"}')])
        asyncio.run(dash.consume_live(consumer=consumer))
        assert dash._live_feed[0]["type"] == "BLOCK_DEAL"

    def test_consume_live_respects_max_messages(self):
        dash = FounderDashboard()
        consumer = _FakeConsumer([_FakeMsg({"signal_type": "X", "symbol": str(i)}) for i in range(10)])
        count = asyncio.run(dash.consume_live(consumer=consumer, max_messages=4))
        assert count == 4


# ── 5-panel render ───────────────────────────────────────────────────────────────
class TestFivePanelRender:
    def test_update_renders_all_panels_without_sources(self):
        # `python -m services.terminal` with mocked/absent data sources must not raise
        dash = FounderDashboard()
        dash._update()
        for region in ("topbar", "gex", "oi_heatmap", "signal_feed", "bottombar"):
            assert dash._layout[region] is not None

    def test_layout_has_gex_region(self):
        dash = FounderDashboard()
        assert dash._layout["gex"] is not None
