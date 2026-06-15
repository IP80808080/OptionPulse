"""
ConversionEngine — Trial → Paid conversion funnel (TRIAL.2).

The mechanics that turn a free trial into a paying subscriber:

  • Day-7 **hard gate** — expire the trial and email the upgrade links.
  • **FOMO "what you missed"** — a category+symbol-only teaser of the paid-visible
    alerts the trial user did NOT receive (drives curiosity, leaks no market data).
  • **Razorpay upgrade URLs** + an embeddable upgrade CTA box for every trial email.

Boundary posture (boundary-guardian ALLOW + 4 conditions, TRIAL.2):

  • B-CMP-3 (no paid-data leak) — the FOMO teaser DELEGATES to the existing TRIAL.1
    ``TrialOnboarding.compute_signals_missed``, single-sourcing the no-leak guarantee:
    only the signal-type *category* and *symbol* cross to the free tier — never strike /
    OI / PCR / premium / **confidence**. ``missed_count`` (a plain category count) is the
    only numeric in trial-facing output. The PLAYBOOK sketch embedded ``confidence:.0f%``
    in the teaser and CTA; that is DROPPED here as a tier leak, consistent with TRIAL.1.
  • B-CMP-3 (access layer) — ``apply_hard_gate`` expires the trial via
    ``trial_expires_at = NOW()``; ``TierGuard`` is the sole runtime authority that derives
    the ``trial_expired`` state from that timestamp (see ``tier_guard.py``).
  • B-CMP-2 (append-only) — the ``trial_expired`` event is written INSERT-only through
    ``ComplianceStore.audit()``. The ``users`` UPDATE is a normal mutable-table write
    (``users`` is not an append-only compliance table).
  • Schema-safety — migration 003's ``tier`` CHECK only allows founder/paid/trial, so the
    PLAYBOOK's literal ``UPDATE users SET tier='trial_expired'`` would violate the
    constraint. We expire by timestamp instead (matching the P3.2 ``TrialDigestEmailer``).
  • B-AI-1 (descriptive only) — every rendered body and CTA passes ``FILTER.is_safe``
    before send; a suppressed send is logged at WARNING, never dropped silently. Copy uses
    "alert"/"activity" wording only — the advice-filter blocks the word "signal" regardless
    of intent, so it never appears in trial-facing strings or templates.
  • B-SEC-1 — ``listmonk`` / ``pg`` / ``compliance_store`` are injected; this module holds
    no credentials. The opaque ``trial_<uuid>`` user id is the only value placed in URLs.

Synchronous and dict-based, matching ``TrialOnboarding`` / the P3.2 emailers.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from string import Template
from urllib.parse import urlencode

from services.delivery.email import render
from services.enrichment.advice_filter import FILTER
from services.onboarding.trial_onboarding import TrialOnboarding

log = logging.getLogger(__name__)

#: Razorpay-backed upgrade landing page.
UPGRADE_URL_BASE = "https://optionpulse.in/upgrade"
#: Listmonk transactional template that wraps the locally-rendered HTML body
#: (the same Tier-2 wrapper the trial digest / onboarding emails use).
TEMPLATE_ID_TRIAL = 12

#: Embeddable upgrade CTA box ($-substitution). "alerts"/"activity" wording only —
#: never the word "signal" (advice-filter blocks it) and no numeric market data.
UPGRADE_CTA_HTML = (
    '<div style="background:#FFF3CD;padding:16px;border-radius:8px;margin:16px 0">'
    '<strong>$missed_count more alerts were detected today — visible to paid members.</strong>'
    '<br>Latest activity: $teaser<br>'
    '<a href="$upgrade_url" style="background:#1a73e8;color:white;padding:8px 16px;'
    'text-decoration:none;border-radius:4px">Upgrade Now &mdash; &#8377;499/month</a></div>'
)


class ConversionEngine:
    def __init__(self, listmonk, pg_conn, compliance_store, ch_client=None) -> None:
        self._listmonk = listmonk
        self._pg = pg_conn
        self._audit = compliance_store
        # Single-source the B-CMP-3 no-leak FOMO teaser from TRIAL.1.
        self._fomo = TrialOnboarding(listmonk, pg_conn, compliance_store, ch_client)

    # ── upgrade URL ──────────────────────────────────────────────────────────────

    def generate_upgrade_url(self, user_id, source: str, plan: str = "monthly") -> str:
        """Razorpay upgrade link carrying the user id, utm_source and plan."""
        qs = urlencode({"user_id": user_id, "utm_source": source, "plan": plan})
        return f"{UPGRADE_URL_BASE}?{qs}"

    # ── day-7 hard gate ──────────────────────────────────────────────────────────

    def apply_hard_gate(self, user: dict, now: datetime | None = None) -> bool:
        """Expire the trial (schema-safe), audit it append-only, email upgrade links.

        Returns True if the trial-expired email was sent (False if the advice-filter
        suppressed the body — the expiry + audit still happen regardless).
        """
        now = now or datetime.now(timezone.utc)
        user_id = user["user_id"]

        cur = self._pg.cursor()
        # Schema-safe expiry: tier CHECK forbids 'trial_expired', so expire by timestamp.
        # TierGuard derives the trial_expired access state from trial_expires_at.
        cur.execute(
            "UPDATE users SET trial_expires_at = %s WHERE user_id = %s",
            (now, user_id),
        )
        self._pg.commit()

        # B-CMP-2: append-only audit via ComplianceStore (INSERT only, never UPDATE).
        self._audit.audit(
            "trial_expired",
            user_id=str(user_id),
            actor="conversion_engine",
            details={"reason": "day7_hard_gate"},
        )
        log.info("trial hard-gated user=%s", user_id)

        missed = self.craft_what_you_missed(user_id, now=now)
        body = render(
            "trial_expired.html",
            {
                "name": user.get("username", ""),
                "missed_count": str(missed["missed_count"]),
                "missed_teaser": missed["teaser"],
                "upgrade_monthly_url": self.generate_upgrade_url(user_id, "trial_expired", "monthly"),
                "upgrade_annual_url": self.generate_upgrade_url(user_id, "trial_expired", "annual"),
            },
        )
        # B-AI-1: never send a body that trips the advice-filter; log the suppression.
        if not FILTER.is_safe(body):
            log.warning(
                "trial_expired email suppressed (B-AI-1) user=%s violations=%s",
                user_id, FILTER.which_banned(body),
            )
            return False
        return bool(
            self._listmonk.send_transactional(
                user["email"],
                TEMPLATE_ID_TRIAL,
                {"subject": "Your OptionPulse trial has ended", "body": body},
            )
        )

    # ── FOMO "what you missed" (B-CMP-3: category + symbol only, no numerics) ──────

    def craft_what_you_missed(self, user_id, lookback_days: int = 1,
                              now: datetime | None = None) -> dict:
        """Summarise the paid-visible alerts the trial user did NOT receive.

        Delegates to ``TrialOnboarding.compute_signals_missed`` (the single source of the
        B-CMP-3 no-leak teaser — category + symbol only). ``missed_count`` is the only
        numeric returned; NO confidence / OI / PCR / strike / premium ever crosses the
        tier boundary.
        """
        missed = self._fomo.compute_signals_missed(user_id, now=now)
        if not missed:
            return {
                "missed_count": 0,
                "best_signal_type": "",
                "best_signal_symbol": "",
                "teaser": "Paid members saw additional market activity today.",
            }
        best = missed[0]
        return {
            "missed_count": len(missed),
            "best_signal_type": best["signal_type"],
            "best_signal_symbol": best["symbol"],
            "teaser": best["teaser_description"],
        }

    # ── embeddable upgrade CTA box ───────────────────────────────────────────────

    def render_upgrade_cta(self, user_id, source: str, now: datetime | None = None) -> str:
        """Render the upgrade CTA box for embedding in any trial email.

        Returns "" if the advice-filter trips (logged) so an unsafe CTA is never embedded.
        """
        missed = self.craft_what_you_missed(user_id, now=now)
        cta = Template(UPGRADE_CTA_HTML).safe_substitute(
            missed_count=missed["missed_count"],
            teaser=missed["teaser"],
            upgrade_url=self.generate_upgrade_url(user_id, source),
        )
        # B-AI-1: never embed an unsafe CTA.
        if not FILTER.is_safe(cta):
            log.warning(
                "upgrade CTA suppressed (B-AI-1) user=%s violations=%s",
                user_id, FILTER.which_banned(cta),
            )
            return ""
        return cta
