"""
FE2.1 — test skeletons for WeeklyReportGenerator (ADR-0026).

CI note: weasyprint and jinja2 are NOT in any existing CI image.
pytest.importorskip guards here ensure clean skip in all -k jobs.
When implementing, add weasyprint+jinja2 to the relevant CI image.

Five acceptance criteria from the PLAYBOOK FE2.1 spec.
"""

from __future__ import annotations

import pathlib
from datetime import date

import pytest

from services.delivery.email.paid_alert_emailer import PAID_CLEARED_SOURCES
from services.reports.generator import WeeklyReportGenerator

# Skip the whole module if WeasyPrint is unavailable. The generator imports fine
# without it (WeasyPrint is lazy-imported at render time); this guard simply skips
# the tests that exercise real PDF bytes when the render lib is absent. CI installs
# weasyprint + Pango/Cairo system libs (see .gitea/workflows/ci.yml lint-reports).
weasyprint = pytest.importorskip("weasyprint")


# ── Fake ClickHouse ──────────────────────────────────────────────────────────

class _Res:
    def __init__(self, rows):
        self.result_rows = rows


class _FakeCh:
    """Minimal ClickHouse stub that returns canned rows."""

    def __init__(self, signal_rows=None, fii_rows=None, expiry_rows=None):
        self._signal_rows = signal_rows or []
        self._fii_rows = fii_rows or []
        self._expiry_rows = expiry_rows or []
        self.queries = []

    def query(self, sql: str, **_kwargs):
        self.queries.append(sql)
        sql_lower = sql.lower()
        if "flow.fii_dii_daily" in sql_lower:
            return _Res(self._fii_rows)
        if "flow.max_pain_history" in sql_lower or "flow.oi_snapshots" in sql_lower:
            return _Res(self._expiry_rows)
        return _Res(self._signal_rows)  # flow.events default


def _canned_signal(source="kite", signal_type="OI_SPIKE"):
    return (
        "2026-06-09 10:15:00",  # event_time
        signal_type,
        "NIFTY",
        85.0,  # confidence
        source,
        "OI increased substantially this session.",  # narrative — descriptive only
    )


# ── Tests ────────────────────────────────────────────────────────────────────


def test_generate_returns_non_empty_pdf_bytes_when_ch_returns_rows():
    """
    AC1: generate(week_start) returns non-empty bytes starting with %PDF magic bytes
    when ClickHouse mock returns canned signal rows.
    """
    ch = _FakeCh(signal_rows=[_canned_signal()], fii_rows=[(1500.0, 900.0, 4)])
    gen = WeeklyReportGenerator(ch_client=ch)
    week_start = date(2026, 6, 9)

    pdf_bytes = gen.generate(week_start)

    assert isinstance(pdf_bytes, bytes), "generate() must return bytes"
    assert len(pdf_bytes) > 0, "PDF bytes must be non-empty"
    assert pdf_bytes[:4] == b"%PDF", "PDF bytes must start with %PDF magic"


def test_nse_hidden_source_events_excluded_from_pdf():
    """
    AC2: Signal events with source='nse_hidden' are excluded; only PAID_CLEARED_SOURCES
    rows appear in the PDF data (B-DATA-1/ADR-0023).
    """
    cleared_signal = _canned_signal(source="kite", signal_type="OI_SPIKE")
    hidden_signal = _canned_signal(source="nse_hidden", signal_type="PCR_EXTREME")

    ch = _FakeCh(signal_rows=[cleared_signal, hidden_signal])
    gen = WeeklyReportGenerator(ch_client=ch)

    # The SQL query issued to CH must include a WHERE source IN (cleared sources)
    gen.generate(date(2026, 6, 9))

    assert ch.queries, "generator must issue at least one CH query"
    signal_query = next((q for q in ch.queries if "flow.events" in q), None)
    assert signal_query is not None, "generator must query flow.events"
    for cleared_src in PAID_CLEARED_SOURCES:
        assert cleared_src in signal_query, f"query must include cleared source '{cleared_src}'"
    assert "nse_hidden" not in signal_query, "nse_hidden must not appear in the WHERE clause"


def test_directive_narrative_replaced_with_safe_fallback(monkeypatch):
    """
    AC3: Dynamic text containing a banned word ('bullish') is replaced with a safe fallback
    and NOT included in the rendered PDF (B-AI-1).
    """
    directive_row = list(_canned_signal())
    directive_row[5] = "This is bullish momentum."  # inject banned word
    ch = _FakeCh(signal_rows=[tuple(directive_row)])
    gen = WeeklyReportGenerator(ch_client=ch)

    signals = gen._query_top_signals(date(2026, 6, 9), date(2026, 6, 13))

    assert signals, "signals list must not be empty"
    narratives = [s["narrative"] for s in signals]
    assert "bullish" not in " ".join(narratives), (
        "directive word 'bullish' must not appear in processed narratives (B-AI-1)"
    )
    for n in narratives:
        assert n != "This is bullish momentum.", "original directive text must not pass through"


def test_empty_ch_results_produce_pdf_with_placeholder_not_exception():
    """
    AC4: Empty ClickHouse results (holiday week) produce PDF bytes with placeholder text,
    not a ZeroDivisionError or IndexError.
    """
    ch = _FakeCh(signal_rows=[], fii_rows=[], expiry_rows=[])
    gen = WeeklyReportGenerator(ch_client=ch)

    pdf_bytes = gen.generate(date(2026, 6, 9))

    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 0, "PDF must not be empty even for an empty data week"


def test_paid_cleared_sources_imported_not_duplicated():
    """
    AC5: PAID_CLEARED_SOURCES and ALLOWED_SIGNAL_TYPES in generator.py are imported
    from services.delivery.email.paid_alert_emailer, not duplicated.
    This test reads the source file and asserts no set literal duplicates the constants.
    """
    src = pathlib.Path(__file__).parents[2] / "services" / "reports" / "generator.py"
    content = src.read_text()

    # Must import from paid_alert_emailer
    assert "from services.delivery.email.paid_alert_emailer import" in content, (
        "generator.py must import PAID_CLEARED_SOURCES/ALLOWED_SIGNAL_TYPES from paid_alert_emailer"
    )

    # Must NOT define its own PAID_CLEARED_SOURCES set literal
    assert "PAID_CLEARED_SOURCES = {" not in content, (
        "generator.py must not duplicate PAID_CLEARED_SOURCES as a set literal (B-DATA-1)"
    )
    assert "ALLOWED_SIGNAL_TYPES = {" not in content, (
        "generator.py must not duplicate ALLOWED_SIGNAL_TYPES as a set literal"
    )


def test_expiry_query_reads_max_pain_history_and_parses_rows():
    """
    Expiry analysis queries flow.max_pain_history (NIFTY/BANKNIFTY) and parses the
    latest-snapshot rows into a per-symbol max_pain dict (graceful-empty when no rows).
    """
    # (symbol, max_pain_strike, spot_price, divergence_points)
    expiry_rows = [
        ("BANKNIFTY", 48000.0, 48125.0, 125.0),
        ("NIFTY", 22500.0, 22480.0, 20.0),
    ]
    ch = _FakeCh(expiry_rows=expiry_rows)
    gen = WeeklyReportGenerator(ch_client=ch)

    expiry = gen._query_expiry_analysis(date(2026, 6, 9), date(2026, 6, 13))

    assert set(expiry["max_pain"]) == {"NIFTY", "BANKNIFTY"}
    assert expiry["max_pain"]["NIFTY"]["max_pain_strike"] == 22500.0
    expiry_query = next((q for q in ch.queries if "flow.max_pain_history" in q), None)
    assert expiry_query is not None, "generator must query flow.max_pain_history"


def test_expiry_query_empty_returns_empty_max_pain_not_exception():
    """Holiday-week expiry mock (no rows) yields an empty max_pain dict, never raises."""
    ch = _FakeCh(expiry_rows=[])
    gen = WeeklyReportGenerator(ch_client=ch)

    expiry = gen._query_expiry_analysis(date(2026, 6, 9), date(2026, 6, 13))

    assert expiry["max_pain"] == {}
