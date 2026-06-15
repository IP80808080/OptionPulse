"""
TrialFunnelAnalytics — trial → paid conversion funnel instrumentation (TRIAL.3).

Records funnel events to ``flow.trial_events`` (ClickHouse MergeTree) and produces the
daily conversion report sent to the founder's Telegram (Tier 0) at 19:00 IST. This is the
measurement layer that establishes the baseline for the 8–12% conversion target.

Funnel event_types (the stages, in order):
  ``signup`` → ``email_sent`` / ``email_opened`` / ``email_clicked_upgrade``
            → ``day7_reached`` → ``upgraded`` / ``churned``

Boundary posture:
  • B-AI-1 — the daily report is descriptive numeric funnel metrics (counts, %); it is
    re-checked with ``FILTER.is_safe`` before send and uses no advisory wording. The word
    "signal" never appears (the advice-filter blocks it) — copy says "signups"/"upgrades".
  • B-CMP-3 — analytics are founder-facing (Tier 0) operational metrics; no paid-tier
    market data is read or delivered, only funnel event counts.
  • B-CMP-2 — ``flow.trial_events`` is an analytics table (MergeTree, 365-day TTL), NOT a
    compliance table; the append-only status_attestations/audit_log rule is not implicated.
  • B-SEC-1 — ``ch_client`` and the telegram client are injected; this module holds no
    credentials. APScheduler is lazy-imported so the module imports clean where it is absent.

Schema note: ``user_id`` is a String (the users PK is TEXT — ``trial_<uuid>``), NOT the
spec's UInt64. Inserts are positional (the project's clickhouse-connect convention) and
provide all five columns including ``ts`` (so no reliance on the column DEFAULT). Reports
are synchronous, matching ``TrialDigestEmailer`` / the founder senders.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover - zoneinfo ships with py3.9+
    ZoneInfo = None  # type: ignore[assignment]

from services.enrichment.advice_filter import FILTER

log = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata") if ZoneInfo else None
TABLE = "flow.trial_events"

#: The trial-email days whose open/click rates the report breaks out.
FUNNEL_EMAIL_DAYS = (1, 5, 7)

#: Known funnel event types (documentation; record_event does not hard-validate).
EVENT_TYPES = frozenset(
    {"signup", "email_sent", "email_opened", "email_clicked_upgrade",
     "day7_reached", "upgraded", "churned"}
)


class TrialFunnelAnalytics:
    #: Daily 19:00 IST founder report (APScheduler cron fields).
    CRON = {"hour": 19, "minute": 0}

    def __init__(self, ch_client) -> None:
        self._ch = ch_client

    # ── event recording ──────────────────────────────────────────────────────────

    def record_event(self, user_id, event_type: str, trial_day: int = 0,
                     metadata: dict | None = None, ts: datetime | None = None) -> None:
        """Append one funnel event to ``flow.trial_events`` (positional insert).

        ``trial_day`` is supplied by the caller (the onboarding/conversion code knows the
        day) rather than recomputed here, keeping this service ClickHouse-only.
        """
        if self._ch is None:
            return
        ts = ts or datetime.now(timezone.utc)
        try:
            self._ch.insert(
                TABLE,
                [[str(user_id), event_type, int(trial_day), json.dumps(metadata or {}), ts]],
            )
        except Exception as exc:  # noqa: BLE001 - analytics must never break the caller
            log.warning("trial_events insert failed user=%s event=%s: %s",
                        user_id, event_type, exc)

    # ── reports ──────────────────────────────────────────────────────────────────

    def daily_funnel_report(self, lookback_days: int = 30) -> dict:
        """Funnel counts + conversion rate over the last ``lookback_days`` days."""
        signups = email_opens = day7_reached = upgraded = 0
        if self._ch is not None:
            try:
                res = self._ch.query(
                    """
                    SELECT
                        countDistinctIf(user_id, event_type = 'signup')          AS signups,
                        countDistinctIf(user_id, event_type = 'email_opened')     AS email_opens,
                        countDistinctIf(user_id, event_type = 'day7_reached')     AS day7_reached,
                        countDistinctIf(user_id, event_type = 'upgraded')         AS upgraded
                    FROM flow.trial_events
                    WHERE ts >= now() - INTERVAL %(days)s DAY
                    """,
                    parameters={"days": lookback_days},
                )
                rows = res.result_rows
                if rows:
                    signups, email_opens, day7_reached, upgraded = (int(v) for v in rows[0])
            except Exception as exc:  # noqa: BLE001
                log.warning("daily_funnel_report query failed: %s", exc)
        conversion_rate = round(upgraded / signups * 100, 1) if signups else 0.0
        return {
            "signups": signups,
            "email_opens": email_opens,
            "day7_reached": day7_reached,
            "upgraded": upgraded,
            "conversion_rate": conversion_rate,
            "lookback_days": lookback_days,
        }

    def email_open_rates_by_day(self) -> dict:
        """Per trial-email day (1/5/7): sent, opened, clicked_upgrade counts."""
        out: dict[int, dict] = {d: {"sent": 0, "opened": 0, "clicked": 0} for d in FUNNEL_EMAIL_DAYS}
        if self._ch is None:
            return out
        for day in FUNNEL_EMAIL_DAYS:
            try:
                res = self._ch.query(
                    """
                    SELECT
                        countIf(event_type = 'email_sent')             AS sent,
                        countIf(event_type = 'email_opened')           AS opened,
                        countIf(event_type = 'email_clicked_upgrade')  AS clicked
                    FROM flow.trial_events
                    WHERE trial_day = %(day)s
                    """,
                    parameters={"day": day},
                )
                rows = res.result_rows
                if rows:
                    sent, opened, clicked = (int(v) for v in rows[0])
                    out[day] = {"sent": sent, "opened": opened, "clicked": clicked}
            except Exception as exc:  # noqa: BLE001
                log.warning("email_open_rates query failed day=%s: %s", day, exc)
        return out

    def format_report(self, report: dict | None = None) -> str:
        """Render the daily funnel report as descriptive plain text (B-AI-1 safe)."""
        report = report or self.daily_funnel_report()
        opens = self.email_open_rates_by_day()
        lines = [
            f"OptionPulse Trial Funnel — last {report['lookback_days']} days",
            f"Signups: {report['signups']}",
            f"Email opens: {report['email_opens']}",
            f"Day 7 reached: {report['day7_reached']}",
            f"Upgrades: {report['upgraded']}",
            f"Conversion rate: {report['conversion_rate']}%",
            "Email opens by day:",
        ]
        for day in FUNNEL_EMAIL_DAYS:
            d = opens[day]
            lines.append(f"  Day {day}: sent {d['sent']}, opened {d['opened']}, clicked {d['clicked']}")
        return "\n".join(lines)

    def send_daily_report(self, telegram) -> bool:
        """Build + advice-filter + send the funnel report to the founder's Telegram."""
        text = self.format_report()
        # B-AI-1: never send a body that trips the advice-filter (defensive — the report
        # is pure metrics, but the gate runs on every delivered text).
        if not FILTER.is_safe(text):
            log.warning("trial funnel report suppressed (B-AI-1): %s", FILTER.which_banned(text))
            return False
        if telegram is None or not hasattr(telegram, "send_message"):
            log.warning("trial funnel report: no telegram sender configured")
            return False
        try:
            telegram.send_message(text)
            return True
        except Exception as exc:  # noqa: BLE001
            log.warning("trial funnel report telegram send failed: %s", exc)
            return False

    def schedule_daily(self, scheduler, telegram):
        """Register the 19:00 IST daily founder report (APScheduler, lazy-imported)."""
        from apscheduler.triggers.cron import CronTrigger  # type: ignore[import]

        scheduler.add_job(
            self.send_daily_report,
            trigger=CronTrigger(timezone=IST, **self.CRON),
            args=[telegram],
            id="trial_funnel_daily_report",
            misfire_grace_time=300,
        )
        return scheduler
