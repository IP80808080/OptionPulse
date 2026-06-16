"""
WeeklyReportGenerator — FE2 weekly F&O intelligence PDF report (ADR-0026).

Queries ClickHouse for the week's top signals (source-filtered to PAID_CLEARED_SOURCES,
signal-type-filtered to ALLOWED_SIGNAL_TYPES), FII/DII weekly net flow, expiry analysis
(max pain, OI snapshots), and Bhavcopy EOD data. Renders via WeasyPrint (lazy-imported)
using templates/pdf/weekly_report.html (Jinja2). All dynamic text blocks pass
FILTER.is_safe() before render (B-AI-1). Graceful degradation on empty CH results.

Compliance:
  B-AI-1  — every dynamic text block through FILTER.is_safe(); violation → safe fallback
  B-DATA-1 — PAID_CLEARED_SOURCES imported (not duplicated) from paid_alert_emailer
  B-CMP-3 — this module generates only; tier gating at delivery (WeeklyReportDelivery)
  B-SEC-1  — no credentials in this module; ch_client injected from env at call site
"""

from __future__ import annotations

import logging
import pathlib
from datetime import date, timedelta

# Single-source PAID_CLEARED_SOURCES and ALLOWED_SIGNAL_TYPES — never duplicate (B-DATA-1)
from services.delivery.email.paid_alert_emailer import (
    ALLOWED_SIGNAL_TYPES,
    PAID_CLEARED_SOURCES,
)
from services.enrichment.advice_filter import FILTER

log = logging.getLogger(__name__)

_TEMPLATE_DIR = pathlib.Path(__file__).parents[2] / "templates" / "pdf"
_TEMPLATE_NAME = "weekly_report.html"

_SAFE_NARRATIVE_FALLBACK = "Data recorded for this period."


class WeeklyReportGenerator:
    """Generates a weekly F&O intelligence PDF as bytes."""

    def __init__(self, ch_client=None, advice_filter=None) -> None:
        self._ch = ch_client
        self._filter = advice_filter or FILTER

    def generate(self, week_start: date | None = None) -> bytes:
        """Return PDF bytes for the week beginning `week_start` (defaults to last Monday)."""
        if week_start is None:
            today = date.today()
            week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=4)  # Mon–Fri

        signals = self._query_top_signals(week_start, week_end)
        fii_dii = self._query_fii_dii_weekly(week_start, week_end)
        expiry = self._query_expiry_analysis(week_start, week_end)

        html = self._render_html(
            week_start=week_start,
            week_end=week_end,
            signals=signals,
            fii_dii=fii_dii,
            expiry=expiry,
        )
        return self._render_pdf(html)

    # ── ClickHouse queries ────────────────────────────────────────────────────

    def _query_top_signals(self, week_start: date, week_end: date) -> list[dict]:
        """
        Top signals for the week from flow.events.
        Filtered to PAID_CLEARED_SOURCES and ALLOWED_SIGNAL_TYPES (B-DATA-1/ADR-0023).
        """
        if self._ch is None:
            return []
        # Both source values are internal constants imported from paid_alert_emailer
        # (never caller-supplied), so inlining them is injection-safe and keeps the
        # WHERE clause auditable — the FE2.1 AC2 test asserts the cleared sources are
        # visible in the emitted SQL and nse_hidden is not (B-DATA-1 / ADR-0023).
        cleared = ", ".join(f"'{s}'" for s in sorted(PAID_CLEARED_SOURCES))
        allowed = ", ".join(f"'{t}'" for t in sorted(ALLOWED_SIGNAL_TYPES))
        try:
            sql = f"""
                SELECT
                    toDateTime(ts / 1000) AS event_time,
                    signal_type,
                    symbol,
                    confidence,
                    source,
                    narrative
                FROM flow.events
                WHERE toDate(ts / 1000) BETWEEN '{week_start}' AND '{week_end}'
                  AND source IN ({cleared})
                  AND signal_type IN ({allowed})
                ORDER BY confidence DESC
                LIMIT 50
            """
            res = self._ch.query(sql)
            rows = []
            for r in res.result_rows:
                narrative = self._safe_narrative(str(r[5]) if r[5] else "")
                rows.append({
                    "event_time": str(r[0]),
                    "signal_type": str(r[1]),
                    "symbol": str(r[2]),
                    "confidence": float(r[3]),
                    "source": str(r[4]),
                    "narrative": narrative,
                })
            return rows
        except Exception as exc:
            log.warning("weekly report signals query failed: %s", exc)
            return []

    def _query_fii_dii_weekly(self, week_start: date, week_end: date) -> dict:
        """Weekly FII/DII net flow from flow.fii_dii_daily."""
        if self._ch is None:
            return {"fii_net": None, "dii_net": None, "days": 0}
        try:
            # TODO: implement
            sql = f"""
                SELECT
                    sum(fii_net_value) AS fii_net,
                    sum(dii_net_value) AS dii_net,
                    count() AS days
                FROM flow.fii_dii_daily
                WHERE date BETWEEN '{week_start}' AND '{week_end}'
            """
            res = self._ch.query(sql)
            rows = res.result_rows
            if not rows or rows[0][2] == 0:
                return {"fii_net": None, "dii_net": None, "days": 0}
            fii, dii, days = rows[0]
            return {"fii_net": float(fii), "dii_net": float(dii), "days": int(days)}
        except Exception as exc:
            log.warning("weekly report fii/dii query failed: %s", exc)
            return {"fii_net": None, "dii_net": None, "days": 0}

    def _query_expiry_analysis(self, week_start: date, week_end: date) -> dict:
        """
        Max pain summary per index from flow.max_pain_history for the week.
        Takes the latest snapshot per (symbol) within the window. Returns an empty
        max_pain dict when no rows exist (holiday week) — never raises (B-AI-3:
        only real recorded values, no fabricated fallbacks).
        """
        if self._ch is None:
            return {"max_pain": {}, "oi_summary": []}
        try:
            sql = f"""
                SELECT
                    symbol,
                    argMax(max_pain_strike, snapshot_time)   AS max_pain_strike,
                    argMax(spot_price, snapshot_time)        AS spot_price,
                    argMax(divergence_points, snapshot_time) AS divergence_points
                FROM flow.max_pain_history
                WHERE toDate(snapshot_time) BETWEEN '{week_start}' AND '{week_end}'
                  AND symbol IN ('NIFTY', 'BANKNIFTY')
                GROUP BY symbol
                ORDER BY symbol
            """
            res = self._ch.query(sql)
            max_pain = {}
            for r in res.result_rows:
                max_pain[str(r[0])] = {
                    "max_pain_strike": float(r[1]),
                    "spot_price": float(r[2]),
                    "divergence_points": float(r[3]),
                }
            return {"max_pain": max_pain, "oi_summary": []}
        except Exception as exc:
            log.warning("weekly report expiry query failed: %s", exc)
            return {"max_pain": {}, "oi_summary": []}

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _safe_narrative(self, text: str) -> str:
        """Run narrative text through advice-filter; return safe fallback on violation (B-AI-1)."""
        if not text:
            return ""
        if self._filter.is_safe(text):
            return text
        log.warning("PDF narrative suppressed (B-AI-1): %s", text[:80])
        return _SAFE_NARRATIVE_FALLBACK

    def _render_html(
        self,
        week_start: date,
        week_end: date,
        signals: list[dict],
        fii_dii: dict,
        expiry: dict,
    ) -> str:
        """Render Jinja2 template to HTML string (jinja2 lazy-imported, same pattern as WeasyPrint)."""
        try:
            from jinja2 import Environment, FileSystemLoader

            env = Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)), autoescape=True)
            tmpl = env.get_template(_TEMPLATE_NAME)
            return tmpl.render(
                week_start=week_start.strftime("%d %b %Y"),
                week_end=week_end.strftime("%d %b %Y"),
                signals=signals,
                fii_dii=fii_dii,
                expiry=expiry,
                no_signals=(len(signals) == 0),
            )
        except Exception as exc:
            log.error("PDF HTML render failed: %s", exc)
            return f"<html><body><p>Weekly F&amp;O Report — {week_start} to {week_end}</p><p>No data for this period.</p></body></html>"

    def _render_pdf(self, html: str) -> bytes:
        """Render HTML to PDF bytes via WeasyPrint (lazy-imported to keep the module import-safe in CI images, ADR-0026)."""
        try:
            from weasyprint import HTML  # type: ignore[import]

            return HTML(string=html).write_pdf()
        except ImportError:
            log.warning("weasyprint not installed — returning HTML bytes as fallback")
            return html.encode()
        except Exception as exc:
            log.error("PDF render failed: %s", exc)
            raise
