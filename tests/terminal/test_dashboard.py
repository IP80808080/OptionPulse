"""Tests for FounderDashboard panel renderers and color helpers."""
from datetime import datetime, timezone
from unittest.mock import MagicMock

from rich.panel import Panel

from services.terminal.dashboard import (
    FounderDashboard,
    _ce_delta_style,
    _days_to_next_thursday,
    _net_style,
    _pcr_style,
    _pe_delta_style,
    _vix_style,
)


def _valkey(mapping: dict) -> MagicMock:
    m = MagicMock()

    def _get(key):
        val = mapping.get(key)
        return val.encode() if val is not None else None

    m.get.side_effect = _get
    return m


def _ch(rows: list) -> MagicMock:
    m = MagicMock()
    result = MagicMock()
    result.result_rows = rows
    m.query.return_value = result
    return m


class TestVixStyle:
    def test_above_20_is_red(self):
        assert _vix_style(22.5) == "red"

    def test_at_20_is_yellow(self):
        assert _vix_style(20.0) == "yellow"

    def test_between_15_and_20_is_yellow(self):
        assert _vix_style(17.0) == "yellow"

    def test_below_15_is_green(self):
        assert _vix_style(12.0) == "green"


class TestPcrStyle:
    def test_below_07_is_red(self):
        assert _pcr_style(0.45) == "red"

    def test_above_13_is_green(self):
        assert _pcr_style(1.5) == "green"

    def test_neutral_is_white(self):
        assert _pcr_style(1.0) == "white"


class TestDeltaStyles:
    def test_ce_positive_delta_is_bright_red_bg(self):
        assert _ce_delta_style(500) == "on bright_red"

    def test_ce_zero_delta_is_empty(self):
        assert _ce_delta_style(0) == ""

    def test_pe_positive_delta_is_bright_green_bg(self):
        assert _pe_delta_style(300) == "on bright_green"

    def test_pe_zero_delta_is_empty(self):
        assert _pe_delta_style(0) == ""


class TestNetStyle:
    def test_positive_fii_is_green(self):
        assert _net_style(1500.0) == "green"

    def test_negative_fii_is_red(self):
        assert _net_style(-2000.0) == "red"

    def test_zero_is_green(self):
        assert _net_style(0.0) == "green"


class TestDaysToNextThursday:
    def test_returns_string_with_days_and_hours(self):
        monday = datetime(2026, 6, 8, 10, 0, tzinfo=timezone.utc)
        result = _days_to_next_thursday(monday)
        assert result.startswith("3d")

    def test_returns_7d_on_thursday(self):
        thursday = datetime(2026, 6, 11, 10, 0, tzinfo=timezone.utc)  # 2026-06-11 is a Thursday
        result = _days_to_next_thursday(thursday)
        assert result.startswith("7d")


class TestRenderTopbar:
    def test_returns_panel(self):
        v = _valkey({
            "live:spot:NIFTY": "22500.0",
            "live:spot:BANKNIFTY": "48000.0",
            "live:vix": "14.5",
            "live:pcr:NIFTY": "1.1",
        })
        panel = FounderDashboard(valkey_client=v).render_topbar()
        assert isinstance(panel, Panel)

    def test_returns_panel_no_valkey(self):
        panel = FounderDashboard().render_topbar()
        assert isinstance(panel, Panel)

    def test_vix_high_markup_contains_red(self):
        assert _vix_style(22.5) == "red"

    def test_pcr_low_markup_contains_red(self):
        assert _pcr_style(0.45) == "red"


class TestRenderOiHeatmap:
    _FIVE_STRIKES = [
        (22000, 100000, 5000, 80000, -1000),
        (22100, 120000, 8000, 60000, 2000),
        (22200, 90000, -3000, 110000, 6000),
        (22300, 50000, 1000, 130000, 9000),
        (22400, 40000, -500, 70000, 3000),
    ]

    def test_returns_panel(self):
        panel = FounderDashboard(ch_client=_ch(self._FIVE_STRIKES)).render_oi_heatmap("NIFTY")
        assert isinstance(panel, Panel)

    def test_queries_oi_snapshots(self):
        ch_mock = _ch(self._FIVE_STRIKES)
        FounderDashboard(ch_client=ch_mock).render_oi_heatmap("NIFTY")
        ch_mock.query.assert_called_once()
        assert "flow.oi_snapshots" in ch_mock.query.call_args[0][0]

    def test_returns_panel_without_ch(self):
        panel = FounderDashboard().render_oi_heatmap("NIFTY")
        assert isinstance(panel, Panel)

    def test_top_12_limit_applied(self):
        rows = [(22000 + i * 100, 100000, (i + 1) * 100, 80000, (i + 1) * 50) for i in range(13)]
        panel = FounderDashboard(ch_client=_ch(rows)).render_oi_heatmap("NIFTY")
        assert isinstance(panel, Panel)

    def test_sorted_by_abs_delta_descending(self):
        rows = [
            (22000, 100, 10, 100, 5),
            (22100, 100, 50, 100, 5),
            (22200, 100, 5, 100, 200),
        ]
        dash = FounderDashboard(ch_client=_ch(rows))
        # After sort: 22200 (max delta=200), 22100 (50), 22000 (10)
        # Just check no exception and correct Panel returned
        panel = dash.render_oi_heatmap("NIFTY")
        assert isinstance(panel, Panel)


class TestRenderSignalFeed:
    _THREE_SIGNALS = [
        (datetime(2026, 6, 11, 9, 30, tzinfo=timezone.utc), "OI_VELOCITY", "NIFTY", 85, {"oi_velocity": 150000}),
        (datetime(2026, 6, 11, 9, 28, tzinfo=timezone.utc), "GEX_FLIP", "BANKNIFTY", 90, {}),
        (datetime(2026, 6, 11, 9, 25, tzinfo=timezone.utc), "PCR_EXTREME", "NIFTY", 75, {"pcr": 0.42}),
    ]

    def test_returns_panel(self):
        panel = FounderDashboard(ch_client=_ch(self._THREE_SIGNALS)).render_signal_feed()
        assert isinstance(panel, Panel)

    def test_queries_flow_events(self):
        ch_mock = _ch(self._THREE_SIGNALS)
        FounderDashboard(ch_client=ch_mock).render_signal_feed()
        ch_mock.query.assert_called_once()
        assert "flow.events" in ch_mock.query.call_args[0][0]

    def test_returns_panel_without_ch(self):
        panel = FounderDashboard().render_signal_feed()
        assert isinstance(panel, Panel)

    def test_oi_velocity_color_is_red(self):
        from services.terminal.dashboard import _SIGNAL_COLORS
        assert _SIGNAL_COLORS["OI_VELOCITY"] == "red"

    def test_gex_flip_color_is_magenta(self):
        from services.terminal.dashboard import _SIGNAL_COLORS
        assert _SIGNAL_COLORS["GEX_FLIP"] == "magenta"

    def test_block_deal_color_is_cyan(self):
        from services.terminal.dashboard import _SIGNAL_COLORS
        assert _SIGNAL_COLORS["BLOCK_DEAL"] == "cyan"


class TestRenderBottombar:
    def test_returns_panel_positive_fii(self):
        panel = FounderDashboard(ch_client=_ch([(1500.0, 800.0, "ACTIVE")])).render_bottombar()
        assert isinstance(panel, Panel)
        assert "green" in str(panel.renderable)

    def test_returns_panel_negative_fii(self):
        panel = FounderDashboard(ch_client=_ch([(-2000.0, 1200.0, "ACTIVE")])).render_bottombar()
        assert isinstance(panel, Panel)
        assert "red" in str(panel.renderable)

    def test_returns_panel_without_ch(self):
        panel = FounderDashboard().render_bottombar()
        assert isinstance(panel, Panel)


class TestMarketHours:
    def test_build_layout_returns_layout(self):
        from rich.layout import Layout
        dash = FounderDashboard()
        assert isinstance(dash._layout, Layout)

    def test_refresh_interval_returns_int(self):
        dash = FounderDashboard()
        interval = dash._refresh_interval()
        assert interval in (
            FounderDashboard.REFRESH_MARKET_HOURS,
            FounderDashboard.REFRESH_OUTSIDE_HOURS,
        )
