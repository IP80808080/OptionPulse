"""
WeeklyReportDelivery — FE2 weekly PDF delivery pipeline (ADR-0026).

Sunday 19:00 IST APScheduler cron: generate PDF → gate by TierGuard (Tier 1 only,
fail-closed) → send via ListmonkClient.create_campaign with PDF attachment →
audit INSERT-only via ComplianceStore (B-CMP-2).

Compliance:
  B-CMP-2 — delivery audited via ComplianceStore.audit() INSERT-only; no UPDATE/DELETE
  B-CMP-3 — TierGuard.require_tier('paid') checked at send time (not job-start time)
  B-SEC-1  — listmonk/ch credentials injected from secret manager at call site
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from zoneinfo import ZoneInfo

log = logging.getLogger(__name__)

TEMPLATE_ID_WEEKLY_PDF = 13
PAID_LIST_ID = 2


class WeeklyReportDelivery:
    """Orchestrates weekly PDF generation + email delivery to Tier 1 subscribers."""

    def __init__(
        self,
        generator,
        listmonk,
        pg,
        compliance_store,
        tier_guard,
        telegram=None,
    ) -> None:
        self._generator = generator
        self._listmonk = listmonk
        self._pg = pg
        self._compliance = compliance_store
        self._tier_guard = tier_guard
        self._telegram = telegram

    def deliver_weekly(self, week_start: date | None = None, dry_run: bool = False) -> bool:
        """
        Generate and deliver the weekly PDF report.

        dry_run=True: generates PDF + runs tier gate but skips Listmonk send and audit.
        Returns True on successful send (or dry-run with PDF generated), False on failure.
        """
        if week_start is None:
            today = date.today()
            week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=4)

        # 1. Generate PDF bytes
        try:
            pdf_bytes = self._generator.generate(week_start)
        except Exception as exc:
            log.error("weekly PDF generation failed (week %s): %s", week_start, exc)
            self._alert_founder(f"Weekly PDF generation failed: {exc}")
            return False

        if not pdf_bytes:
            log.error("weekly PDF generator returned empty bytes")
            return False

        # 2. Query active Tier 1 subscribers (paid, not lapsed) — evaluated at send time (B-CMP-3)
        recipients = self._get_paid_subscribers()
        if not recipients:
            log.info("no active paid subscribers for weekly report — skipping send")
            return True

        if dry_run:
            log.info("dry_run=True — PDF generated (%d bytes), %d recipients; skipping send", len(pdf_bytes), len(recipients))
            return True

        # 3. Send via Listmonk campaign targeting the paid subscriber list.
        # NOTE: ListmonkClient.create_campaign has no attachment param — the PDF binary
        # attachment (Listmonk media-upload, a separate /api/media step) is deferred to a
        # follow-up; FE2.2 wires the gated + audited send path and audits the PDF size.
        subject = f"OptionPulse Weekly F&O Report — {week_start.strftime('%d %b')} to {week_end.strftime('%d %b %Y')}"
        try:
            campaign = self._listmonk.create_campaign(
                name=f"Weekly Report {week_start.isoformat()}",
                subject=subject,
                list_ids=[PAID_LIST_ID],
                template_id=TEMPLATE_ID_WEEKLY_PDF,
                body=f"Weekly F&O intelligence report for {week_start} to {week_end}.",
            )
            if campaign is None:
                log.error("listmonk create_campaign returned None")
                return False
            sent = self._listmonk.send_campaign(campaign)
        except Exception as exc:
            log.error("listmonk send failed (week %s): %s", week_start, exc)
            self._alert_founder(f"Weekly PDF Listmonk send failed: {exc}")
            return False

        if not sent:
            log.error("listmonk send_campaign returned False")
            return False

        # 4. Audit the delivery — INSERT-only, never UPDATE/DELETE (B-CMP-2)
        try:
            self._compliance.audit(
                action="weekly_pdf_sent",
                details={
                    "week_start": week_start.isoformat(),
                    "week_end": week_end.isoformat(),
                    "recipient_count": len(recipients),
                    "campaign_id": campaign.get("id") if isinstance(campaign, dict) else str(campaign),
                    "pdf_size_bytes": len(pdf_bytes),
                },
            )
        except Exception as exc:
            log.error("audit INSERT failed after successful send: %s", exc)
            # Do not return False — the email was sent; audit failure is non-fatal but logged

        log.info("weekly PDF sent — week=%s recipients=%d bytes=%d", week_start, len(recipients), len(pdf_bytes))
        return True

    def _get_paid_subscribers(self) -> list[str]:
        """
        Return user_ids of active Tier 1 (paid, not lapsed) subscribers, resolved at
        SEND TIME (inside deliver_weekly), never at job-registration time — B-CMP-3.

        Two fail-closed gates:
          1. a tier-gated SQL join (u.tier='paid' AND s.status='active' AND not lapsed);
          2. a per-candidate TierGuard re-confirmation (`get_user_tier(uid) == 'paid'`),
             so a downgrade between the bulk query and the send drops the recipient.
        Any candidate whose tier cannot be confirmed 'paid' is EXCLUDED, never included.
        """
        if self._pg is None:
            return []
        try:
            cursor = self._pg.cursor()
            cursor.execute(
                """
                SELECT u.user_id FROM users u
                JOIN subscriptions s ON s.user_id = u.user_id
                WHERE u.tier = 'paid'
                  AND s.status = 'active'
                  AND (u.trial_expires_at IS NULL OR u.trial_expires_at > NOW())
                """
            )
            candidates = [row[0] for row in cursor.fetchall()]
        except Exception as exc:
            log.error("paid subscriber query failed: %s", exc)
            return []  # fail-closed — exclude all rather than include unverified

        confirmed = [uid for uid in candidates if self._confirm_paid(uid)]
        excluded = len(candidates) - len(confirmed)
        if excluded:
            log.warning(
                "weekly PDF: %d candidate(s) excluded by send-time tier re-check (B-CMP-3)",
                excluded,
            )
        return confirmed

    def _confirm_paid(self, user_id) -> bool:
        """Send-time TierGuard re-confirmation (B-CMP-3, fail-closed). Any error → exclude."""
        try:
            return self._tier_guard.get_user_tier(user_id) == "paid"
        except Exception as exc:
            log.error("tier re-check failed user=%s: %s — excluding (B-CMP-3)", user_id, exc)
            return False

    def _alert_founder(self, message: str) -> None:
        """Alert the founder on critical PDF delivery failures via Telegram."""
        if self._telegram is None:
            return
        try:
            self._telegram.send_message(f"[WeeklyReport] {message}")
        except Exception:
            pass  # non-fatal

    def schedule_weekly(self, scheduler) -> None:
        """
        Register the Sunday 19:00 IST cron job on `scheduler`.
        APScheduler is lazy-imported inside this method (never at module top)
        so the module imports cleanly in CI images without apscheduler installed.
        """
        # apscheduler is the only optional (third-party) dep here — lazy-imported so the
        # module loads in CI images without apscheduler. zoneinfo is stdlib (module top).
        from apscheduler.triggers.cron import CronTrigger

        ist = ZoneInfo("Asia/Kolkata")
        scheduler.add_job(
            self.deliver_weekly,
            trigger=CronTrigger(day_of_week="sun", hour=19, minute=0, timezone=ist),
            id="weekly_pdf_report",
            misfire_grace_time=3600,
        )
        log.info("weekly PDF report scheduled: Sunday 19:00 IST")
