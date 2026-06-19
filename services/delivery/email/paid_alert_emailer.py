"""
PaidAlertEmailer — near-real-time signal emails for Tier 1 (PUBLIC PAID).

Gating is enforced here, at the access layer (B-CMP-3), and is non-bypassable:
the recipient list is produced by a tier-gated SQL join (``tier='paid'`` AND an
``active`` subscription), never trusted from a caller. Three further gates apply
before any email is sent:

  1. Signal-type allowlist  — only the Tier-1 core signal subset is emailable.
  2. Confidence floor (60)  — paid tier minimum (matches the confidence engine's
                              tier_min_from_confidence PAID threshold, P2.6).
  3. Data-source clearance  — only signals whose source ToS permits commercial
                              redistribution may reach paying subscribers
                              (B-DATA-1). Kite is cleared (PRB-003 CLOSED) and
                              NSE Bhavcopy is public domain; nse_hidden (PRB-002),
                              shoonya (PRB-004), alice (PRB-005) and bse (PRB-006)
                              stay BLOCKED until their ToS review closes. The
                              allowlist expands as each PRB resolves.

Every rendered email is re-checked through the advice-filter before send (B-AI-1) —
a defensive second gate after the upstream narrative filter. A per-subscriber daily
cap (20) prevents alert-fatigue / spam. Listmonk creds come from secrets (B-SEC-1).

This module operates on the flattened ``EnrichedEvent.to_dict()`` event dict (the
``flow.enriched`` wire shape), consistent with the P3.1 engine.
"""

from __future__ import annotations

import logging
from datetime import date

from services.enrichment.advice_filter import FILTER

from . import render

log = logging.getLogger(__name__)

TEMPLATE_ID_PAID = 11
MIN_CONFIDENCE = 60.0
MAX_EMAILS_PER_DAY_PER_SUBSCRIBER = 20

ALLOWED_SIGNAL_TYPES = {
    "OI_SPIKE", "PCR_EXTREME", "BLOCK_DEAL", "BULK_DEAL", "FII_CAPITULATION",
    "FII_ACCUMULATION", "SHORT_COVER", "LONG_UNWIND", "PUT_WRITING", "CALL_WRITING",
    "DELIVERY_SPIKE", "INSIDER_BUY", "MAX_PAIN_DIVERGENCE", "INDIA_VIX_THRESHOLD",
    "EXPIRY_SETUP",
}

#: Sources whose ToS currently permits commercial (paid) redistribution of derived
#: signals. Conservative default-deny: anything not listed is blocked for paid until
#: its PRB closes. Kite = PRB-003 CLOSED; Bhavcopy = public domain (no PRB).
PAID_CLEARED_SOURCES = {"kite", "bhavcopy", "nse_bhavcopy"}


class PaidAlertEmailer:
    def __init__(self, listmonk, pg_conn, valkey=None) -> None:
        self._listmonk = listmonk
        self._pg = pg_conn
        self._valkey = valkey

    def process_enriched_event(self, event: dict) -> None:
        """Filter, then fan out a paid alert to every matching active subscriber."""
        signal_type = event.get("signal_type", "")
        if signal_type not in ALLOWED_SIGNAL_TYPES:
            return
        confidence = event.get("confidence")
        if confidence is None or confidence < MIN_CONFIDENCE:
            return
        if not self._source_cleared_for_paid(event):
            log.info(
                "paid alert blocked: source=%s not ToS-cleared (B-DATA-1) signal=%s",
                event.get("source", ""),
                signal_type,
            )
            return

        for subscriber in self._query_paid_subscribers_matching(event):
            if self._daily_count(subscriber["id"]) >= MAX_EMAILS_PER_DAY_PER_SUBSCRIBER:
                log.debug("daily cap reached subscriber=%s", subscriber["id"])
                continue
            self.send_paid_alert(subscriber, event)

    def _source_cleared_for_paid(self, event: dict) -> bool:
        """Condition 1 (B-DATA-1): only ToS-cleared sources reach paid subscribers."""
        return event.get("source", "") in PAID_CLEARED_SOURCES

    def send_paid_alert(self, subscriber: dict, event: dict) -> bool:
        """Render + advice-filter + send a single paid alert. Returns True on send."""
        # BUG-17: filter the NARRATIVE STRING itself BEFORE it is interpolated into HTML.
        # Filtering only the rendered HTML can mask a directive narrative — HTML tags/
        # entities/comments split or encode words (cf. the FE2.3 surviving-comment bug) —
        # and is the wrong layer for a B-AI-1 check. Screen the descriptive content first;
        # the post-render check below stays as a backstop.
        narrative = event.get("narrative", "") or ""
        if narrative and not FILTER.is_safe(narrative):
            log.warning(
                "paid alert suppressed (B-AI-1, narrative) signal=%s violations=%s",
                event.get("signal_type", ""),
                FILTER.which_banned(narrative),
            )
            return False
        confidence = event.get("confidence") or 0
        strike = event.get("strike")
        body = render(
            "paid_alert.html",
            {
                "signal_type": event.get("signal_type", ""),
                "symbol": event.get("symbol", ""),
                "strike": f"{int(strike)}{event.get('option_type', '')}" if strike else "-",
                "confidence": f"{confidence:.0f}",
                "key_numbers": self._key_numbers(event),
                "context": self._context(event),
                "narrative": event.get("narrative", ""),
            },
        )
        # B-AI-1: never send an email that trips the SEBI advice filter.
        if not FILTER.is_safe(body):
            log.warning(
                "paid alert suppressed (B-AI-1) signal=%s violations=%s",
                event.get("signal_type", ""),
                FILTER.which_banned(body),
            )
            return False

        subject = (
            f"{event.get('signal_type', '')}: {event.get('symbol', '')} "
            f"(Confidence: {confidence:.0f})"
        )
        ok = self._listmonk.send_transactional(
            subscriber["email"],
            TEMPLATE_ID_PAID,
            {"subject": subject, "body": body, **event},
        )
        if ok:
            self._increment_daily_count(subscriber["id"])
        return ok

    @staticmethod
    def _key_numbers(event: dict) -> str:
        bits = []
        if event.get("oi_change") is not None:
            bits.append(f"OI change {event['oi_change']:+,} lots")
        if event.get("pcr") is not None:
            bits.append(f"PCR {event['pcr']:.2f}")
        if event.get("india_vix") is not None:
            bits.append(f"India VIX {event['india_vix']:.1f}")
        return "; ".join(bits) or "see narrative"

    @staticmethod
    def _context(event: dict) -> str:
        bits = []
        if event.get("fii_net_today") is not None:
            bits.append(f"FII net Rs {event['fii_net_today']:+,.0f} Cr")
        if event.get("max_pain") is not None:
            bits.append(f"max pain {event['max_pain']}")
        if event.get("days_to_expiry") is not None:
            bits.append(f"{event['days_to_expiry']} day(s) to expiry")
        return "; ".join(bits) or "-"

    # ── tier-gated recipient query (B-CMP-3, Condition 2: non-bypassable) ──────

    def _query_paid_subscribers_matching(self, event: dict) -> list[dict]:
        symbol = event.get("symbol", "")
        signal_type = event.get("signal_type", "")
        confidence = event.get("confidence") or 0
        cur = self._pg.cursor()
        cur.execute(
            """
            SELECT u.id, u.email, uf.instruments, uf.signal_types, uf.min_confidence
            FROM users u
            JOIN subscriptions s ON s.user_id = u.id
            LEFT JOIN user_filters uf ON uf.user_id = u.id AND uf.is_active = TRUE
            WHERE u.tier = 'paid'
              AND s.status = 'active'
              AND (uf.instruments IS NULL OR uf.instruments = '{}' OR %(symbol)s = ANY(uf.instruments))
              AND (uf.signal_types IS NULL OR uf.signal_types = '{}' OR %(signal_type)s = ANY(uf.signal_types))
              AND (uf.min_confidence IS NULL OR uf.min_confidence <= %(confidence)s)
            """,
            {"symbol": symbol, "signal_type": signal_type, "confidence": confidence},
        )
        rows = cur.fetchall()
        return [
            {
                "id": r[0],
                "email": r[1],
                "instruments": r[2],
                "signal_types": r[3],
                "min_confidence": r[4],
            }
            for r in rows
        ]

    # ── per-subscriber daily cap (Valkey) ─────────────────────────────────────

    def _daily_key(self, subscriber_id) -> str:
        return f"email:daily:{subscriber_id}:{date.today().isoformat()}"

    def _daily_count(self, subscriber_id) -> int:
        if self._valkey is None:
            return 0
        raw = self._valkey.get(self._daily_key(subscriber_id))
        return int(raw) if raw else 0

    def _increment_daily_count(self, subscriber_id) -> None:
        if self._valkey is None:
            return
        key = self._daily_key(subscriber_id)
        count = self._valkey.incr(key)
        if count == 1:
            self._valkey.expire(key, 86400)
