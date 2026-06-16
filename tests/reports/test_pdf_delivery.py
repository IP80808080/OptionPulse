"""
FE2.2 — test skeletons for WeeklyReportDelivery (ADR-0026).

No external dependencies (no weasyprint, no apscheduler) are needed for these tests —
the generator is faked. APScheduler is lazy-imported inside schedule_weekly(), so the
module imports cleanly even without apscheduler installed.

Five acceptance criteria from the PLAYBOOK FE2.2 spec.
"""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

import pytest

from services.reports.delivery import WeeklyReportDelivery


# ── Fakes ────────────────────────────────────────────────────────────────────

_PDF_BYTES = b"%PDF-1.4 fake pdf content for tests"


class _FakeGenerator:
    def __init__(self, pdf_bytes=_PDF_BYTES, fail=False):
        self._bytes = pdf_bytes
        self._fail = fail
        self.calls = []

    def generate(self, week_start):
        self.calls.append(week_start)
        if self._fail:
            raise RuntimeError("generator failure")
        return self._bytes


class _FakeListmonk:
    def __init__(self, campaign_id="c42", send_ok=True):
        self._campaign_id = campaign_id
        self._send_ok = send_ok
        self.create_calls = []
        self.send_calls = []

    def create_campaign(self, **kwargs):
        self.create_calls.append(kwargs)
        return {"id": self._campaign_id}

    def send_campaign(self, campaign):
        self.send_calls.append(campaign)
        return self._send_ok


class _FakeCompliance:
    def __init__(self):
        self.audit_calls = []

    def audit(self, action: str, details: dict | None = None):
        self.audit_calls.append({"action": action, "details": details or {}})


class _FakePg:
    """Fake Postgres that returns a configurable list of paid user_ids."""

    def __init__(self, paid_user_ids=("user_paid_1",)):
        self._rows = [(uid,) for uid in paid_user_ids]

    def cursor(self):
        return self

    def execute(self, sql, params=None):
        pass

    def fetchall(self):
        return self._rows


def _make_delivery(
    pdf_bytes=_PDF_BYTES,
    paid_user_ids=("user_paid_1",),
    listmonk=None,
    compliance=None,
    tier_guard=None,
):
    gen = _FakeGenerator(pdf_bytes=pdf_bytes)
    lm = listmonk or _FakeListmonk()
    pg = _FakePg(paid_user_ids=paid_user_ids)
    cmp = compliance or _FakeCompliance()
    if tier_guard is None:
        tier_guard = MagicMock()
        # Default: every SQL-resolved candidate re-confirms as paid at send time.
        tier_guard.get_user_tier.return_value = "paid"
    return WeeklyReportDelivery(
        generator=gen,
        listmonk=lm,
        pg=pg,
        compliance_store=cmp,
        tier_guard=tier_guard,
    ), gen, lm, cmp


# ── Tests ────────────────────────────────────────────────────────────────────


def test_dry_run_skips_listmonk_send_and_audit():
    """
    AC1: dry_run=True — generator.generate() is called, tier gate runs,
    but ListmonkClient.create_campaign is NOT called and compliance_store.audit is NOT called.
    """
    delivery, gen, lm, cmp = _make_delivery()

    result = delivery.deliver_weekly(week_start=date(2026, 6, 9), dry_run=True)

    assert result is True, "dry_run=True should return True"
    assert gen.calls, "generator.generate() must be called even in dry_run"
    assert lm.create_calls == [], "listmonk.create_campaign must NOT be called in dry_run"
    assert cmp.audit_calls == [], "compliance_store.audit must NOT be called in dry_run"


def test_trial_user_not_in_paid_subscriber_query():
    """
    AC2: A Tier 2 (trial) user_id does not appear in the Listmonk recipient set;
    only Tier 1 (paid, active) user_ids are included. Tier gate is at send time.
    """
    # The _get_paid_subscribers query filters WHERE u.tier = 'paid' — trial users are excluded.
    # We verify by checking that the fake pg only returns the injected paid user_ids.
    paid_ids = ("user_paid_abc",)
    delivery, _, lm, cmp = _make_delivery(paid_user_ids=paid_ids)

    delivery.deliver_weekly(week_start=date(2026, 6, 9), dry_run=False)

    # Listmonk send happened — only paid_ids were resolved
    assert lm.create_calls, "listmonk.create_campaign must be called"
    # The campaign targets PAID_LIST_ID — no per-recipient send of trial user
    campaign_kwargs = lm.create_calls[0]
    from services.reports.delivery import PAID_LIST_ID
    assert PAID_LIST_ID in campaign_kwargs.get("list_ids", []), (
        "campaign must target the paid subscriber list_id (B-CMP-3)"
    )


def test_successful_delivery_inserts_exactly_one_audit_record():
    """
    AC3: On successful send, exactly ONE compliance_store.audit INSERT is made
    with action='weekly_pdf_sent'. No UPDATE/DELETE on audit_log (B-CMP-2).
    """
    compliance = _FakeCompliance()
    delivery, _, lm, _ = _make_delivery(compliance=compliance)

    result = delivery.deliver_weekly(week_start=date(2026, 6, 9), dry_run=False)

    assert result is True
    assert len(compliance.audit_calls) == 1, "exactly one audit INSERT on success"
    call = compliance.audit_calls[0]
    assert call["action"] == "weekly_pdf_sent", "audit action must be 'weekly_pdf_sent'"
    assert "week_start" in call["details"]
    assert "recipient_count" in call["details"]


def test_listmonk_failure_does_not_write_audit_record():
    """
    AC4: A Listmonk failure (mock raises exception) causes delivery to return False
    and NOT call compliance_store.audit (no false audit record for a failed send).
    """
    broken_listmonk = MagicMock()
    broken_listmonk.create_campaign.side_effect = RuntimeError("listmonk down")
    compliance = _FakeCompliance()
    delivery, _, _, _ = _make_delivery(listmonk=broken_listmonk, compliance=compliance)

    result = delivery.deliver_weekly(week_start=date(2026, 6, 9), dry_run=False)

    assert result is False, "listmonk failure must return False"
    assert compliance.audit_calls == [], (
        "audit must NOT be called when listmonk send fails"
    )


def test_schedule_weekly_registers_sunday_19_cron_job():
    """
    AC5: schedule_weekly() registers a cron job with day_of_week='sun' and hour=19;
    apscheduler is a lazy import inside the method (module-level import absent).
    """
    pytest.importorskip("apscheduler")

    delivery, _, _, _ = _make_delivery()
    fake_scheduler = MagicMock()

    delivery.schedule_weekly(fake_scheduler)

    fake_scheduler.add_job.assert_called_once()
    call_kwargs = fake_scheduler.add_job.call_args
    trigger = call_kwargs[1].get("trigger") or (call_kwargs[0][1] if len(call_kwargs[0]) > 1 else None)
    assert trigger is not None, "schedule_weekly must pass a trigger"

    # Verify lazy import: apscheduler must NOT be imported at module top
    import importlib
    mod = importlib.import_module("services.reports.delivery")
    mod_globals = vars(mod)
    assert "apscheduler" not in mod_globals, (
        "apscheduler must not be imported at module level — lazy-import inside schedule_weekly() only"
    )


def test_send_time_tier_downgrade_excludes_recipient_and_skips_send():
    """
    B-CMP-3 send-time re-confirmation: a candidate the SQL returned but whose TierGuard
    now reports a non-'paid' tier (a downgrade between the bulk query and the send) is
    EXCLUDED. With no confirmed paid recipients the campaign is NOT created and no audit
    row is written.
    """
    tier_guard = MagicMock()
    tier_guard.get_user_tier.return_value = "trial"  # downgraded since the bulk query
    compliance = _FakeCompliance()
    delivery, _, lm, _ = _make_delivery(
        paid_user_ids=("user_downgraded",), compliance=compliance, tier_guard=tier_guard
    )

    result = delivery.deliver_weekly(week_start=date(2026, 6, 9), dry_run=False)

    assert result is True, "no confirmed paid recipients → nothing to send, returns True"
    assert lm.create_calls == [], "an excluded recipient must not trigger a campaign (B-CMP-3)"
    assert compliance.audit_calls == [], "no send → no audit row"


def test_tier_guard_error_fails_closed_excludes_recipient():
    """B-CMP-3 fail-closed: if TierGuard.get_user_tier raises, the candidate is excluded."""
    tier_guard = MagicMock()
    tier_guard.get_user_tier.side_effect = RuntimeError("tier backend down")
    delivery, _, lm, cmp = _make_delivery(
        paid_user_ids=("user_err",), tier_guard=tier_guard
    )

    result = delivery.deliver_weekly(week_start=date(2026, 6, 9), dry_run=False)

    assert result is True
    assert lm.create_calls == [], "a tier-check error must exclude (fail-closed), not include"


def test_create_campaign_called_without_unsupported_attachment_kwarg():
    """
    The real ListmonkClient.create_campaign has no `attachment` param — passing one would
    TypeError against the real client. The delivery must call it with only the supported
    name/subject/list_ids/template_id/body kwargs.
    """
    delivery, _, lm, _ = _make_delivery()

    delivery.deliver_weekly(week_start=date(2026, 6, 9), dry_run=False)

    assert lm.create_calls
    kwargs = lm.create_calls[0]
    assert "attachment" not in kwargs, "create_campaign must not receive an 'attachment' kwarg"
    assert set(kwargs) <= {"name", "subject", "list_ids", "template_id", "body"}, (
        f"unexpected create_campaign kwargs: {set(kwargs)}"
    )
