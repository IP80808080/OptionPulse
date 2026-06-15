"""
TrialOnboarding — Tier-2 (PUBLIC FREE TRIAL) signup + Day 1/5/7 email sequence (TRIAL.1).

Creates a trial user (7-day window), drives the onboarding emails, and builds the
"what paid members saw" FOMO teaser that converts trial → paid. Everything here is
gated for the free tier:

  • B-CMP-2 — the `trial_started` record is written **only** through
    ``ComplianceStore.audit()`` (INSERT-only into the append-only `audit_log`). The
    `users` INSERT is a normal mutable-table write.
  • B-CMP-3 — the endpoint creates users at ``tier='trial'`` explicitly (never paid),
    and ``compute_signals_missed`` returns a teaser with **no numeric market data**
    (no strike / OI / PCR / premium / confidence) — only the signal-type category and
    symbol name, so no paid-tier data leaks to a trial user.
  • B-AI-1 — every rendered email body is re-checked with the advice-filter before
    send; templates use "alert"/"activity", never the word the filter blocks.
  • B-SEC-1 — the ``ListmonkClient`` is injected (it reads creds from the secret
    manager); this module never holds credentials. APScheduler is lazy-imported.

The flow operates on plain dicts and is synchronous, matching the existing
``ListmonkClient`` / P3.2 emailers.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from services.api.auth.tier_guard import (
    TRIAL_INDICES,
    TRIAL_MIN_CONFIDENCE,
    TRIAL_SIGNAL_TYPES,
)
from services.delivery.email import render
from services.delivery.email.trial_digest import TRIAL_DAYS, TRIAL_LIST_ID
from services.enrichment.advice_filter import FILTER

log = logging.getLogger(__name__)

#: Listmonk transactional template that wraps the locally-rendered HTML body.
TEMPLATE_ID_ONBOARD = 13
PAID_MIN_CONFIDENCE = 60.0
UPGRADE_BASE = "https://optionpulse.in/upgrade"

ONBOARDING_EMAILS = {
    1: {"subject": "Welcome to OptionPulse — your Indian F&O alert service",
        "template": "trial_welcome.html"},
    5: {"subject": "2 days left — here's what paid members saw today",
        "template": "trial_day5.html"},
    7: {"subject": "Your last day — upgrade now to keep your alerts",
        "template": "trial_day7.html"},
}


class TrialOnboarding:
    def __init__(self, listmonk, pg_conn, compliance_store, ch_client=None) -> None:
        self._listmonk = listmonk
        self._pg = pg_conn
        self._audit = compliance_store
        self._ch = ch_client

    # ── signup ────────────────────────────────────────────────────────────────

    def onboard_new_user(self, email: str, name: str, now: datetime | None = None) -> dict:
        """Create a trial user, audit it, subscribe + send Day-1. Raises ValueError on dup."""
        now = now or datetime.now(timezone.utc)
        if self._email_exists(email):
            raise ValueError("Email already registered")

        user_id = f"trial_{uuid.uuid4().hex}"
        trial_expires_at = now + timedelta(days=TRIAL_DAYS)
        cur = self._pg.cursor()
        cur.execute(
            """
            INSERT INTO users (user_id, email, username, tier, trial_started_at, trial_expires_at)
            VALUES (%s, %s, %s, 'trial', %s, %s)
            """,
            (user_id, email, name, now, trial_expires_at),
        )
        self._pg.commit()

        # B-CMP-2 (Condition 1): append-only audit via ComplianceStore, never a raw write.
        self._audit.audit(
            "trial_started",
            user_id=user_id,
            actor="trial_onboarding",
            details={"email": email, "trial_expires_at": trial_expires_at.isoformat()},
        )

        try:
            self._listmonk.add_subscriber(email, name, [TRIAL_LIST_ID])
        except Exception as exc:  # noqa: BLE001 - signup must not fail on a list-add hiccup
            log.warning("trial add_subscriber failed email=%s: %s", email, exc)

        self.send_onboarding_email(user_id, 1, now=now)
        return {"user_id": user_id, "trial_expires": trial_expires_at}

    def schedule_followups(self, scheduler, user_id: str, trial_started_at: datetime):
        """Register Day-5 and Day-7 one-off jobs relative to signup (DB-reconstructable)."""
        from apscheduler.triggers.date import DateTrigger  # type: ignore[import]

        for day in (5, 7):
            scheduler.add_job(
                self.send_onboarding_email,
                trigger=DateTrigger(run_date=trial_started_at + timedelta(days=day)),
                args=[user_id, day],
                id=f"trial_{user_id}_day{day}",
            )
        return scheduler

    # ── email send ──────────────────────────────────────────────────────────────

    def send_onboarding_email(self, user_id: str, day: int, now: datetime | None = None) -> bool:
        """Render + advice-filter + send the day's onboarding email. True on send."""
        now = now or datetime.now(timezone.utc)
        spec = ONBOARDING_EMAILS.get(day)
        if spec is None:
            return False
        user = self._query_user(user_id)
        if user is None:
            return False

        expires = user.get("trial_expires_at")
        days_remaining = max(0, (expires - now).days) if expires else 0
        data = {
            "name": user.get("username", ""),
            "trial_expires": expires.strftime("%d %b %Y") if expires else "",
            "days_remaining": str(days_remaining),
            "upgrade_url": f"{UPGRADE_BASE}?utm_source=trial_day{day}",
            "missed": "",
        }
        if day in (5, 7):
            data["missed"] = self._render_missed(self.compute_signals_missed(user_id, now=now))

        body = render(spec["template"], data)
        # B-AI-1 (Condition 3): never send a body that trips the SEBI advice-filter.
        if not FILTER.is_safe(body):
            log.warning(
                "trial onboarding email day=%s suppressed (B-AI-1): %s",
                day, FILTER.which_banned(body),
            )
            return False
        return bool(
            self._listmonk.send_transactional(
                user["email"], TEMPLATE_ID_ONBOARD, {"subject": spec["subject"], "body": body}
            )
        )

    # ── FOMO teaser (B-CMP-3, Condition 2: NO numeric market data) ───────────────

    def compute_signals_missed(self, user_id: str, now: datetime | None = None) -> list[dict]:
        """Paid-visible alerts the trial user did NOT receive — category + symbol only.

        A trial user sees only ``TRIAL_SIGNAL_TYPES`` at confidence ≥ ``TRIAL_MIN_CONFIDENCE``
        on ``TRIAL_INDICES``. Everything else (confidence ≥ paid floor) is "missed".
        The teaser carries NO strike / OI / PCR / premium / confidence — only the
        signal-type label and symbol, so no paid-tier data crosses to the free tier.
        """
        out: list[dict] = []
        for ev in self._todays_events(now=now):
            st = ev.get("signal_type", "")
            sym = ev.get("underlying_index", "") or ev.get("symbol", "")
            conf = ev.get("confidence") or 0
            if conf < PAID_MIN_CONFIDENCE:
                continue
            trial_visible = (
                st in TRIAL_SIGNAL_TYPES
                and conf >= TRIAL_MIN_CONFIDENCE
                and sym in TRIAL_INDICES
            )
            if trial_visible:
                continue
            out.append({
                "signal_type": st,
                "symbol": sym,
                "time": str(ev.get("hour", "")),
                "teaser_description": f"{st.replace('_', ' ').title()} activity on {sym}",
            })
        return out

    @staticmethod
    def _render_missed(missed: list[dict]) -> str:
        if not missed:
            return "<p>Paid members saw additional market activity today.</p>"
        items = "".join(f"<li>{m['teaser_description']}</li>" for m in missed)
        return f"<ul>{items}</ul>"

    # ── DB helpers ────────────────────────────────────────────────────────────────

    def _email_exists(self, email: str) -> bool:
        cur = self._pg.cursor()
        cur.execute("SELECT user_id FROM users WHERE email = %s", (email,))
        return cur.fetchone() is not None

    def _query_user(self, user_id: str) -> dict | None:
        cur = self._pg.cursor()
        cur.execute(
            "SELECT user_id, email, username, trial_expires_at FROM users WHERE user_id = %s",
            (user_id,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        return {"user_id": row[0], "email": row[1], "username": row[2], "trial_expires_at": row[3]}

    def _todays_events(self, now: datetime | None = None) -> list[dict]:
        """Today's derived FlowEvents (ClickHouse `flow.events` — cleared path, ADR-0021)."""
        if self._ch is None:
            return []
        try:
            res = self._ch.query(
                """
                SELECT signal_type, underlying_index, symbol, confidence, toHour(timestamp_ms) AS hour
                FROM flow.events
                WHERE toDate(timestamp_ms / 1000) = today() AND confidence >= %(c)s
                """,
                parameters={"c": PAID_MIN_CONFIDENCE},
            )
            cols = res.column_names
            return [dict(zip(cols, r)) for r in res.result_rows]
        except Exception as exc:  # noqa: BLE001
            log.warning("trial compute_signals_missed query failed: %s", exc)
            return []
