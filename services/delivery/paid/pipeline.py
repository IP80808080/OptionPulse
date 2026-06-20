"""
PaidTierSignalPipeline — 15-min delayed, filtered Tier-1 (PUBLIC PAID) delivery (PAID.1).

An orchestration layer above the already-gated paid delivery components. It does
NOT re-implement any access gate; it adds exactly two things on top of the P3.2
`PaidAlertEmailer` and the P3.3 `TelegramChannelManager`:

  1. an **instrument-universe filter** — Nifty 50 + BankNifty + FinNifty +
     MidcpNifty plus the top-~100 stock F&O names, loaded from
     ``config/paid_tier_universe.yml``; and
  2. a **15-minute delivery delay** — the Tier-1 options-data delay required for
     commercial redistribution, implemented as a Valkey sorted set scored by
     ``deliver_at = now + 900``.

Every other gate is enforced by *delegation* (single source of truth), so this
layer adds no new trust perimeter:

  • **B-DATA-1 source clearance** — ``PAID_CLEARED_SOURCES`` is imported from the
    paid emailer (never duplicated). An uncleared source (``nse_hidden`` PRB-002,
    ``shoonya`` PRB-004, ``alice`` PRB-005, ``bse`` PRB-006 — all now resolved by
    *exclusion* under ADR-0023) is dropped at ingest so it never even enters the
    delay queue, and is re-checked again downstream (defense in depth).
  • **B-CMP-3 tier gating** — :meth:`deliver` takes ONLY an event dict. Subscriber
    resolution + the per-subscriber 20/day cap stay inside
    ``PaidAlertEmailer.process_enriched_event`` (its non-bypassable ``tier='paid'``
    AND active-subscription SQL join). No subscriber identity is ever passed here.
  • **B-AI-1 advice filter** — applied inside the emailer and the channel manager
    before anything ships. This layer never generates, mutates, or strips the
    narrative; the event dict is passed through untouched.

Time is injected via ``now`` (default ``time.time``) so the 15-minute delay is
testable without freezegun (absent from CI). ``DELAY_SECONDS`` is a hard 900s floor
and is never reduced in production — tests advance the injected clock instead.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import yaml

from services.delivery.email.paid_alert_emailer import (
    ALLOWED_SIGNAL_TYPES,
    MIN_CONFIDENCE,
    PAID_CLEARED_SOURCES,
)

log = logging.getLogger(__name__)

DELAY_SECONDS = 900            # 15-minute Tier-1 options delay; hard floor, never reduced
MAX_SIGNALS_PER_DAY = 20       # enforced per-subscriber inside the emailer (delegated)
DELAY_QUEUE_KEY = "paid:delay_queue"

# repo_root/config/paid_tier_universe.yml  (this file: services/delivery/paid/pipeline.py)
_UNIVERSE_PATH = Path(__file__).resolve().parents[3] / "config" / "paid_tier_universe.yml"


def _load_universe(path) -> set[str]:
    data = yaml.safe_load(Path(path).read_text()) or {}
    out: set[str] = set()
    for key in ("indices", "stocks"):
        out.update(str(s).upper() for s in (data.get(key) or []))
    return out


class PaidTierSignalPipeline:
    """Filters + 15-min-delays Tier-1 signals, then delegates gated delivery."""

    def __init__(
        self,
        valkey,
        email_engine,
        telegram_manager,
        *,
        universe=None,
        universe_path=None,
        now=None,
    ) -> None:
        self._valkey = valkey
        self._email = email_engine
        self._telegram = telegram_manager
        if universe is not None:
            self._universe = {str(s).upper() for s in universe}
        else:
            self._universe = _load_universe(universe_path or _UNIVERSE_PATH)
        self._now = now or time.time

    @property
    def universe(self) -> set[str]:
        return self._universe

    # ── ingest (pre-filter + delay-enqueue) ───────────────────────────────────

    def ingest_from_enriched(self, event: dict) -> bool:
        """Pre-filter a flow.enriched event and enqueue with a 15-min delay.

        Returns True if the event was queued, False if it was filtered out. The
        event dict is NOT mutated.
        """
        # BUG-20: paid sees tier_min >= 1 (PAID-grade and broader). tier_min=0 is the
        # FOUNDER-only edge and must never enter the paid queue; the OLD `> 1` did the
        # opposite — it let founder-only (0) through and dropped trial-grade (2, which
        # paid is entitled to). `or 0` maps tier_min=0/None → 0 → dropped (fail closed).
        if (event.get("tier_min") or 0) < 1:
            return False  # founder-only signal — never goes to paid
        confidence = event.get("confidence")
        if confidence is None or confidence < MIN_CONFIDENCE:
            return False
        if event.get("signal_type", "") not in ALLOWED_SIGNAL_TYPES:
            return False
        if (event.get("symbol") or "").upper() not in self._universe:
            return False
        if (event.get("source") or "") not in PAID_CLEARED_SOURCES:
            # B-DATA-1 (ADR-0023): never even queue a source whose ToS is uncleared.
            log.info(
                "paid ingest blocked: source=%s not ToS-cleared signal=%s",
                event.get("source", ""),
                event.get("signal_type", ""),
            )
            return False

        deliver_at = self._now() + DELAY_SECONDS
        payload = json.dumps(event, sort_keys=True)
        self._valkey.zadd(DELAY_QUEUE_KEY, {payload: deliver_at})
        return True

    # ── drain (deliver everything past its 15-min delay) ──────────────────────

    async def drain_delay_queue(self) -> int:
        """Deliver every queued item whose delay has elapsed. Returns count delivered."""
        now = self._now()
        ready = self._valkey.zrangebyscore(DELAY_QUEUE_KEY, 0, now)
        if not ready:
            return 0
        # Remove the same window we just read; newly-ingested items score now+900,
        # so they can never fall inside [0, now] and be dropped unsent.
        self._valkey.zremrangebyscore(DELAY_QUEUE_KEY, 0, now)
        delivered = 0
        for raw in ready:
            try:
                event = json.loads(raw)
            except (ValueError, TypeError) as exc:
                log.warning("paid drain: bad queue payload skipped: %s", exc)
                continue
            await self.deliver(event)
            delivered += 1
        return delivered

    async def deliver(self, event: dict) -> None:
        """Fan out one due signal — delegated to the already-gated components.

        Takes ONLY an event dict (B-CMP-3: no subscriber identity here; subscriber
        resolution and the per-subscriber daily cap live inside the emailer's
        tier-gated query). Each channel is fault-isolated so one failing does not
        block the other.
        """
        try:
            # email — sync; tier-gated subscriber query + 20/day cap + B-AI-1 inside.
            self._email.process_enriched_event(event)
        except Exception as exc:  # noqa: BLE001 - never let one channel block the other
            log.warning("paid email delivery failed: %s", exc)
        try:
            # telegram paid channel — async, posted once; B-DATA-1 + B-AI-1 inside.
            await self._telegram.post_to_paid_channel(event)
        except Exception as exc:  # noqa: BLE001
            log.warning("paid telegram delivery failed: %s", exc)
