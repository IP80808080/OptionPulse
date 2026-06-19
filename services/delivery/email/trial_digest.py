"""
TrialDigestEmailer — EOD digest for Tier 2 (PUBLIC FREE TRIAL) + 7-day hard gate.

Tier-2 access is the narrowest (B-CMP-3): NIFTY/BANKNIFTY only, top-3 signals by
confidence, EOD only. The digest carries an upgrade CTA. On day > 7 the trial is
hard-gated.

DEVIATION FROM SPEC (schema-safety): the PLAYBOOK pseudocode does
``UPDATE users SET tier='trial_expired'`` — but the 003 migration constrains
``tier IN ('founder','paid','trial')``, so that value would violate the CHECK
constraint. Instead the hard gate forces ``trial_expires_at = NOW()`` (the
active-trial query excludes anyone past their expiry), records the event in the
append-only ``audit_log`` (B-CMP-2 — INSERT only, never UPDATE/DELETE), and sends the
expiry email with the Razorpay upgrade link. The DB-layer enforcement of the 7-day
limit is finalised in the TRIAL phase; this is the delivery-side trigger.

Every rendered email is re-checked through the advice-filter before send (B-AI-1).
"""

from __future__ import annotations

import logging
from datetime import date

from services.delivery.email.paid_alert_emailer import PAID_CLEARED_SOURCES
from services.enrichment.advice_filter import FILTER

from . import render

log = logging.getLogger(__name__)

TRIAL_LIST_ID = 3
TEMPLATE_ID_TRIAL = 12
MAX_SIGNALS_TRIAL = 3
TRIAL_DAYS = 7
ALLOWED_SYMBOLS = ("NIFTY", "BANKNIFTY")  # trial: indices only
UPGRADE_URL = "https://optionpulse.in/upgrade"


class TrialDigestEmailer:
    def __init__(self, listmonk, pg_conn, ch_client=None) -> None:
        self._listmonk = listmonk
        self._pg = pg_conn
        self._ch = ch_client

    def run_daily(self) -> None:  # APScheduler: 18:00 IST weekdays
        """Send the trial digest to active trials; hard-gate any past 7 days."""
        signals = self._query_top_signals_today()
        total_today = self._count_signals_today()
        for user in self._query_active_trial_users():
            if self._days_since_signup(user) > TRIAL_DAYS:
                self.apply_hard_gate(user)
            else:
                self.send_trial_digest(user, signals, total_today)

    def send_trial_digest(self, user: dict, signals: list[dict], total_today: int) -> bool:
        """Render + advice-filter + send the trial digest. Returns True on send."""
        shown = signals[:MAX_SIGNALS_TRIAL]
        days_remaining = max(0, TRIAL_DAYS - self._days_since_signup(user))
        hidden = max(0, total_today - len(shown))
        items = "\n".join(
            f"<li>{s.get('signal_type', '')} — {s.get('symbol', '')} "
            f"(confidence {float(s.get('confidence', 0)):.0f})</li>"
            for s in shown
        )
        body = render(
            "trial_digest.html",
            {
                "date": date.today().isoformat(),
                "signals": items,
                "days_remaining": str(days_remaining),
                "hidden_count": str(hidden),
                "upgrade_url": UPGRADE_URL,
            },
        )
        if not FILTER.is_safe(body):  # B-AI-1
            log.warning("trial digest suppressed (B-AI-1) violations=%s", FILTER.which_banned(body))
            return False
        return self._listmonk.send_transactional(
            user["email"], TEMPLATE_ID_TRIAL, {"body": body, "days_remaining": days_remaining}
        )

    def apply_hard_gate(self, user: dict) -> None:
        """Expire the trial (schema-safe), record it append-only, email the upgrade link."""
        cur = self._pg.cursor()
        # Force expiry without violating the tier CHECK constraint (no 'trial_expired').
        # BUG-14: the PK is users.user_id (TEXT), not `id` — `WHERE id` matched nothing,
        # so the 7-day hard gate never actually expired anyone (B-CMP-3).
        cur.execute(
            "UPDATE users SET trial_expires_at = NOW() WHERE user_id = %s",
            (user["user_id"],),
        )
        # B-CMP-2: append-only audit record — INSERT only.
        cur.execute(
            """
            INSERT INTO audit_log (user_id, action, actor, details)
            VALUES (%s, %s, %s, %s)
            """,
            (str(user["user_id"]), "trial_expired", "trial_digest_emailer", "{}"),
        )
        self._pg.commit()
        log.info("trial hard-gated user=%s", user["user_id"])
        self._listmonk.send_transactional(
            user["email"],
            TEMPLATE_ID_TRIAL,
            {"trial_expired": True, "upgrade_url": UPGRADE_URL},
        )

    # ── helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _days_since_signup(user: dict) -> int:
        started = user.get("trial_started_at")
        if started is None:
            return 0
        started_date = started.date() if hasattr(started, "date") else started
        return (date.today() - started_date).days

    def _query_active_trial_users(self) -> list[dict]:
        cur = self._pg.cursor()
        cur.execute(
            """
            SELECT user_id, email, trial_started_at
            FROM users
            WHERE tier = 'trial'
              AND (trial_expires_at IS NULL OR trial_expires_at > NOW())
            """
        )
        return [
            {"user_id": r[0], "email": r[1], "trial_started_at": r[2]}
            for r in cur.fetchall()
        ]

    def _query_top_signals_today(self) -> list[dict]:
        if self._ch is None:
            return []
        try:
            res = self._ch.query(
                """
                SELECT signal_type, symbol, confidence
                FROM flow.events
                WHERE toDate(timestamp_ms / 1000) = today()
                  AND symbol IN %(symbols)s
                  AND source IN %(sources)s
                ORDER BY confidence DESC
                LIMIT %(limit)s
                """,
                parameters={
                    "symbols": ALLOWED_SYMBOLS,
                    "sources": tuple(sorted(PAID_CLEARED_SOURCES)),
                    "limit": MAX_SIGNALS_TRIAL,
                },
            )
            return [
                {"signal_type": r[0], "symbol": r[1], "confidence": r[2]}
                for r in res.result_rows
            ]
        except Exception as exc:
            log.warning("trial top-signals query failed: %s", exc)
            return []

    def _count_signals_today(self) -> int:
        if self._ch is None:
            return 0
        try:
            res = self._ch.query(
                """
                SELECT count() FROM flow.events
                WHERE toDate(timestamp_ms / 1000) = today()
                  AND symbol IN %(symbols)s
                  AND source IN %(sources)s
                """,
                parameters={
                    "symbols": ALLOWED_SYMBOLS,
                    "sources": tuple(sorted(PAID_CLEARED_SOURCES)),
                },
            )
            rows = res.result_rows
            return int(rows[0][0]) if rows else 0
        except Exception as exc:
            log.warning("trial count query failed: %s", exc)
            return 0
