"""
FE2.3 — FE2 weekly-PDF end-to-end validation (deterministic, fake-backed, ADR-0026).

Wires the REAL FE2 components — `WeeklyReportGenerator` (FE2.1) + `WeeklyReportDelivery`
(FE2.2) — together over fakes (no ClickHouse, no Listmonk, no Postgres, no live infra),
so the integrated behaviour is repeatable in CI and locally. These exercise the
compliance-critical seams the FE2 exit gate relies on:

  • PDF bytes are a real, non-empty PDF (`%PDF` magic) — AC1 (needs WeasyPrint;
    per-test importorskip so the module still collects cleanly in jobs without it).
  • the rendered HTML SOURCE carries zero advice-filter banned words — AC2 (B-AI-1
    full-text scan of the template render, incl. HTML comments; fails if a future
    template change introduces directive copy).
  • a trial subscriber is excluded from the send at send time — AC3 (B-CMP-3).
  • exactly one INSERT-only audit row on a successful send — AC4 (B-CMP-2).

These tests run in the `lint-reports` CI job (WeasyPrint + jinja2 installed). They are
NOT selected by the `-k delivery|billing|auth` keyword jobs (the function names match
none of those substrings), and the module imports cleanly (generator/delivery lazy-import
weasyprint/jinja2/apscheduler), so collection in those jobs is a clean deselect.
"""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

import pytest

from services.delivery.email.paid_alert_emailer import PAID_CLEARED_SOURCES
from services.enrichment.advice_filter import FILTER
from services.reports.delivery import PAID_LIST_ID, WeeklyReportDelivery
from services.reports.generator import WeeklyReportGenerator

WEEK_START = date(2026, 6, 9)
WEEK_END = date(2026, 6, 13)


# ── Fake ClickHouse (mirrors tests/reports/test_pdf_generator.py) ─────────────


class _Res:
    def __init__(self, rows):
        self.result_rows = rows


class _FakeCh:
    """Routes by table name to canned rows; descriptive narrative only."""

    def __init__(self, signal_rows=None, fii_rows=None, expiry_rows=None):
        self._signal_rows = signal_rows or []
        self._fii_rows = fii_rows or []
        self._expiry_rows = expiry_rows or []

    def query(self, sql, **_kwargs):
        s = sql.lower()
        if "flow.fii_dii_daily" in s:
            return _Res(self._fii_rows)
        if "flow.max_pain_history" in s or "flow.oi_snapshots" in s:
            return _Res(self._expiry_rows)
        return _Res(self._signal_rows)


def _canned_ch():
    # source must be ToS-cleared for paid (kite); signal_type allowed; narrative descriptive.
    signal = (
        "2026-06-09 10:15:00", "OI_SPIKE", "NIFTY", 85.0, "kite",
        "OI increased substantially this session.",
    )
    fii = [(1500.0, 900.0, 4)]                       # (fii_net, dii_net, days)
    expiry = [("NIFTY", 22500.0, 22480.0, 20.0)]     # (symbol, max_pain, spot, divergence)
    return _FakeCh(signal_rows=[signal], fii_rows=fii, expiry_rows=expiry)


# ── Fake delivery dependencies ────────────────────────────────────────────────


class _FakeListmonk:
    def __init__(self, send_ok=True):
        self._send_ok = send_ok
        self.create_calls = []
        self.send_calls = []

    def create_campaign(self, **kwargs):
        self.create_calls.append(kwargs)
        return 4242  # real client returns an int id

    def send_campaign(self, campaign_id):
        self.send_calls.append(campaign_id)
        return self._send_ok


class _FakeCompliance:
    def __init__(self):
        self.audit_calls = []

    def audit(self, action, user_id="", actor="system", details=None):
        self.audit_calls.append({"action": action, "details": details or {}})


class _FakePg:
    def __init__(self, user_ids):
        self._rows = [(uid,) for uid in user_ids]

    def cursor(self):
        return self

    def execute(self, sql, params=None):
        pass

    def fetchall(self):
        return self._rows


def _make_delivery(ch, user_ids=("u_paid",), tier_map=None, listmonk=None, compliance=None):
    """Real generator + real delivery over fakes. tier_map: user_id -> tier string."""
    gen = WeeklyReportGenerator(ch_client=ch)
    lm = listmonk or _FakeListmonk()
    cmp = compliance or _FakeCompliance()
    tier_guard = MagicMock()
    tier_map = tier_map or {uid: "paid" for uid in user_ids}
    tier_guard.get_user_tier.side_effect = lambda uid: tier_map.get(uid, "trial_expired")
    delivery = WeeklyReportDelivery(
        generator=gen,
        listmonk=lm,
        pg=_FakePg(user_ids),
        compliance_store=cmp,
        tier_guard=tier_guard,
    )
    return delivery, gen, lm, cmp


# ── AC1 — real PDF bytes ──────────────────────────────────────────────────────


def test_full_sunday_run_pdf_bytes_are_valid():
    """AC1: the real generator produces non-empty bytes with the %PDF magic header."""
    pytest.importorskip("weasyprint")  # real PDF render needs WeasyPrint's native libs

    gen = WeeklyReportGenerator(ch_client=_canned_ch())
    pdf = gen.generate(WEEK_START)

    assert isinstance(pdf, bytes) and len(pdf) > 0, "PDF bytes must be non-empty"
    assert pdf[:4] == b"%PDF", "PDF bytes must start with the %PDF magic header"


# ── AC2 — no directive language in the rendered HTML source ───────────────────


def test_pdf_body_contains_no_directive_language():
    """
    AC2 (B-AI-1): a full-text advice-filter scan of the rendered HTML source — both
    the empty (holiday-week placeholder) and the populated render — finds zero banned
    words. Scans the SOURCE (including HTML comments), so it catches directive copy a
    visual-only check would miss. Fails if a future template change adds banned copy.
    """
    pytest.importorskip("jinja2")  # ensure the real template is rendered, not the fallback

    gen = WeeklyReportGenerator(ch_client=None)
    html_empty = gen._render_html(
        WEEK_START, WEEK_END, [], {"fii_net": None, "dii_net": None, "days": 0}, {"max_pain": {}}
    )
    signals = [{
        "event_time": "2026-06-09 10:15:00", "signal_type": "OI_SPIKE",
        "symbol": "NIFTY", "confidence": 85.0,
        "narrative": "OI increased substantially this session.",
    }]
    expiry = {"max_pain": {"NIFTY": {
        "max_pain_strike": 22500.0, "spot_price": 22480.0, "divergence_points": 20.0,
    }}}
    html_pop = gen._render_html(
        WEEK_START, WEEK_END, signals, {"fii_net": 1500.0, "dii_net": 900.0, "days": 4}, expiry
    )

    for label, html in (("empty", html_empty), ("populated", html_pop)):
        assert FILTER.is_safe(html), (
            f"{label} render tripped the advice filter (B-AI-1): {FILTER.which_banned(html)}"
        )
        assert FILTER.which_banned(html) == [], f"{label} render has banned words"


# ── AC3 — tier gate excludes a trial subscriber at send time ──────────────────


def test_trial_user_not_in_listmonk_recipients():
    """
    AC3 (B-CMP-3): a trial subscriber the SQL surfaced is dropped by the send-time
    TierGuard re-confirmation; only the confirmed-paid subscriber drives the send.
    """
    # SQL returns both; tier_guard re-confirms only u_paid as paid (u_trial downgraded).
    delivery, _, lm, _ = _make_delivery(
        _canned_ch(),
        user_ids=("u_paid", "u_trial"),
        tier_map={"u_paid": "paid", "u_trial": "trial"},
    )

    result = delivery.deliver_weekly(week_start=WEEK_START, dry_run=False)

    assert result is True
    assert lm.create_calls, "a confirmed paid subscriber must drive the campaign send"
    kwargs = lm.create_calls[0]
    assert PAID_LIST_ID in kwargs.get("list_ids", []), "campaign must target the paid list"
    # The trial user_id never reaches the campaign payload (gated at send time, B-CMP-3).
    assert "u_trial" not in str(kwargs), "trial user must not appear in the campaign call"


def test_all_trial_cohort_sends_nothing():
    """B-CMP-3 fail-closed: if every candidate downgrades to trial, no campaign, no audit."""
    delivery, _, lm, cmp = _make_delivery(
        _canned_ch(), user_ids=("u_a", "u_b"), tier_map={"u_a": "trial", "u_b": "trial_expired"}
    )

    result = delivery.deliver_weekly(week_start=WEEK_START, dry_run=False)

    assert result is True
    assert lm.create_calls == [], "no confirmed paid recipients → no campaign"
    assert cmp.audit_calls == [], "no send → no audit row"


# ── AC4 — exactly one INSERT-only audit on success ────────────────────────────


def test_audit_insert_on_success():
    """
    AC4 (B-CMP-2): a successful Sunday run writes exactly ONE audit record with
    action='weekly_pdf_sent'; the source clearance and recipient count are recorded.
    """
    compliance = _FakeCompliance()
    delivery, _, _, _ = _make_delivery(_canned_ch(), compliance=compliance)

    result = delivery.deliver_weekly(week_start=WEEK_START, dry_run=False)

    assert result is True
    assert len(compliance.audit_calls) == 1, "exactly one audit INSERT on a successful send"
    call = compliance.audit_calls[0]
    assert call["action"] == "weekly_pdf_sent"
    assert call["details"].get("recipient_count") == 1
    assert call["details"].get("week_start") == WEEK_START.isoformat()


def test_paid_cleared_sources_are_the_only_paid_sources():
    """Guard: the paid PDF source allowlist stays Kite + Bhavcopy only (B-DATA-1/ADR-0023)."""
    assert PAID_CLEARED_SOURCES == {"kite", "bhavcopy", "nse_bhavcopy"}
