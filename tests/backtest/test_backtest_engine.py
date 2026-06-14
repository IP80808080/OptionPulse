"""
FOUNDER.2 — BacktestEngine tests.

No CI job runs `tests/backtest/` (same coverage gap as `tests/signals/`), so these
run locally; they need pandas + rich (both present locally). The advice-filter
assertion (AC4) keeps the SEBI-descriptive guarantee enforced in code, not just prose.
"""
import re
from datetime import date, datetime, timedelta

import pytest

# pandas is absent from the -k auth/billing/delivery CI images, and those jobs run
# `pytest tests/ -k <kw>` which COLLECTS all of tests/ — so guard the whole module to
# a clean skip there (collection-safe), exactly like the fastapi-importorskip tests.
pd = pytest.importorskip("pandas")

from services.backtest.engine import BacktestEngine  # noqa: E402
from services.backtest.report import BacktestReport  # noqa: E402
from services.enrichment.advice_filter import FILTER  # noqa: E402

_COLS = (
    "snapshot_time", "symbol", "strike", "option_type",
    "oi", "oi_delta", "oi_delta_rate", "last_price", "pcr", "underlying_price",
)
_T0 = datetime(2024, 1, 8, 9, 15)


class _Result:
    def __init__(self, rows):
        self.result_rows = rows


class _FakeCH:
    def __init__(self, rows):
        self._rows = rows
        self.queries = []

    def query(self, sql):
        self.queries.append(sql)
        return _Result(self._rows)


def _row(i, *, symbol="NIFTY", strike=22000.0, opt="CE", oi_delta=1000,
         rate=0.0, last_price=100.0, pcr=1.0, spot=None):
    ts = _T0 + timedelta(minutes=3 * i)
    spot = spot if spot is not None else 22000.0 + i * 10.0  # rising tape
    return (ts, symbol, strike, opt, 500000, oi_delta, rate, last_price, pcr, spot)


def _spike_fixture():
    """10 snapshots, one NIFTY 22000 CE strike; a 100k oi_delta spike at index 4."""
    rows = []
    for i in range(10):
        oi_delta = 100_000 if i == 4 else 1000
        rows.append(_row(i, oi_delta=oi_delta))
    return rows


# ── OI_SPIKE replay ───────────────────────────────────────────────────────────────
class TestOiSpike:
    def test_fires_at_correct_snapshot(self):
        eng = BacktestEngine(_FakeCH(_spike_fixture()))
        report = eng.run(date(2024, 1, 8), signal_types=["OI_SPIKE"])
        spikes = [s for s in report.signals_fired if s["signal_type"] == "OI_SPIKE"]
        assert len(spikes) == 1
        # baseline = 4 samples of 1000 → spike must land on snapshot index 4
        assert spikes[0]["snapshot_time"] == _T0 + timedelta(minutes=12)
        assert spikes[0]["symbol"] == "NIFTY"

    def test_no_spike_without_baseline(self):
        # spike on snapshot 1 (only 1 prior sample < SPIKE_MIN_SAMPLES) → no fire
        rows = [_row(0, oi_delta=1000), _row(1, oi_delta=100_000)]
        report = BacktestEngine(_FakeCH(rows)).run(date(2024, 1, 8), ["OI_SPIKE"])
        assert [s for s in report.signals_fired if s["signal_type"] == "OI_SPIKE"] == []

    def test_query_targets_oi_snapshots_for_date(self):
        ch = _FakeCH(_spike_fixture())
        BacktestEngine(ch).run(date(2024, 1, 8), ["OI_SPIKE"])
        assert "flow.oi_snapshots" in ch.queries[0]
        assert "2024-01-08" in ch.queries[0]


# ── accuracy table + P&L attribution ──────────────────────────────────────────────
class TestAccuracyTable:
    def test_columns_and_hit_rate(self):
        eng = BacktestEngine(_FakeCH(_spike_fixture()))
        report = eng.run(date(2024, 1, 8), ["OI_SPIKE"])
        t = report.accuracy_table
        assert list(t.columns) == [
            "signal_type", "count", "avg_confidence",
            "avg_pct_move_15min", "avg_pct_move_30min", "hit_rate_positive",
        ]
        row = t[t["signal_type"] == "OI_SPIKE"].iloc[0]
        assert row["count"] == 1
        # rising tape + OI_SPIKE internal direction = up → 15m move positive → 100% hit
        assert row["avg_pct_move_15min"] > 0
        assert row["hit_rate_positive"] == 100.0

    def test_empty_signals_returns_empty_frame(self):
        t = BacktestEngine().compute_accuracy_table([])
        assert isinstance(t, pd.DataFrame)
        assert t.empty
        assert "hit_rate_positive" in t.columns

    def test_falling_tape_flips_hit(self):
        rows = []
        for i in range(10):
            oi_delta = 100_000 if i == 4 else 1000
            rows.append(_row(i, oi_delta=oi_delta, spot=22000.0 - i * 10.0))  # falling
        report = BacktestEngine(_FakeCH(rows)).run(date(2024, 1, 8), ["OI_SPIKE"])
        row = report.accuracy_table.iloc[0]
        # OI_SPIKE expects up; tape fell → 0% hit
        assert row["hit_rate_positive"] == 0.0


# ── other detectors ───────────────────────────────────────────────────────────────
class TestOtherDetectors:
    def test_pcr_extreme_fires_once_per_snapshot(self):
        rows = [_row(0, pcr=0.4), _row(0, strike=22100.0, pcr=0.4)]  # same snapshot
        report = BacktestEngine(_FakeCH(rows)).run(date(2024, 1, 8), ["PCR_EXTREME"])
        pcrs = [s for s in report.signals_fired if s["signal_type"] == "PCR_EXTREME"]
        assert len(pcrs) == 1  # deduped per (symbol, snapshot)

    def test_oi_velocity_fires_on_index_floor(self):
        rows = [_row(0, rate=150_000)]  # > VELOCITY_INDEX 100k
        report = BacktestEngine(_FakeCH(rows)).run(date(2024, 1, 8), ["OI_VELOCITY"])
        assert any(s["signal_type"] == "OI_VELOCITY" for s in report.signals_fired)

    def test_signal_type_filter_excludes_others(self):
        rows = [_row(0, pcr=0.4, rate=150_000)]
        report = BacktestEngine(_FakeCH(rows)).run(date(2024, 1, 8), ["PCR_EXTREME"])
        assert {s["signal_type"] for s in report.signals_fired} <= {"PCR_EXTREME"}


# ── graceful degradation ──────────────────────────────────────────────────────────
class TestGraceful:
    def test_no_ch_client_returns_empty_report(self):
        report = BacktestEngine().run(date(2024, 1, 8))
        assert report.signals_fired == []
        assert report.accuracy_table.empty

    def test_missing_underlying_price_yields_none_move(self):
        rows = []
        for i in range(6):
            oi_delta = 100_000 if i == 4 else 1000
            rows.append(_row(i, oi_delta=oi_delta, spot=0.0))  # no spot → no attribution
        report = BacktestEngine(_FakeCH(rows)).run(date(2024, 1, 8), ["OI_SPIKE"])
        spike = next(s for s in report.signals_fired if s["signal_type"] == "OI_SPIKE")
        assert spike["pct_move_15min"] is None
        assert spike["is_hit"] is None


# ── SEBI / advice-filter (boundary-guardian condition 1 + AC4) ─────────────────────
class TestComplianceOutput:
    _BANNED_WORDS = re.compile(
        r"\b(bullish|bearish|expected|target|forecast|recommend|should)\b", re.I
    )

    def test_dynamic_cells_pass_advice_filter(self):
        report = BacktestEngine(_FakeCH(_spike_fixture())).run(date(2024, 1, 8))
        for cell in report.dynamic_cells():
            assert FILTER.is_safe(cell), f"advice-filter tripped on: {cell!r}"

    def test_rendered_table_has_no_directional_language(self):
        from rich.console import Console

        report = BacktestEngine(_FakeCH(_spike_fixture())).run(date(2024, 1, 8))
        console = Console(record=True, width=120)
        report.print_rich(console=console)
        text = console.export_text()
        assert not self._BANNED_WORDS.search(text), text

    def test_moves_render_as_signed_floats_not_words(self):
        report = BacktestEngine(_FakeCH(_spike_fixture())).run(date(2024, 1, 8))
        cells = " ".join(report.dynamic_cells())
        assert "%" in cells
        for word in ("up", "down", "rise", "fall", "positive", "negative"):
            assert word not in cells.lower()


# ── CLI (AC3) ─────────────────────────────────────────────────────────────────────
class TestCli:
    def test_main_prints_without_error(self, capsys):
        from services.backtest.__main__ import main

        eng = BacktestEngine(_FakeCH(_spike_fixture()))
        rc = main(["--date", "2024-01-08"], engine=eng)
        assert rc == 0
        out = capsys.readouterr().out
        assert "Backtest" in out

    def test_main_signal_filter_and_report_type(self):
        from services.backtest.__main__ import main

        eng = BacktestEngine(_FakeCH(_spike_fixture()))
        assert main(["--date", "2024-01-08", "--signal", "OI_SPIKE"], engine=eng) == 0

    def test_report_is_backtest_report(self):
        report = BacktestEngine(_FakeCH(_spike_fixture())).run(date(2024, 1, 8))
        assert isinstance(report, BacktestReport)
        assert report.summary_stats["total_signals"] >= 1
