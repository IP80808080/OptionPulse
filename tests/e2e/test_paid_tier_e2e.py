"""
PAID.3 — Paid-tier launch-validation e2e (deterministic, fake-backed).

These wire the real PAID components together and assert the integrated behaviour
without any live infrastructure, so they run in CI / locally and are repeatable:

  • test_full_signal_delivery_path  — a qualifying signal flows through the real
    PaidTierSignalPipeline (filter → 15-min delay → delegation) to BOTH the paid
    email engine and the paid Telegram channel, and NEVER to the public channel;
    a founder-only signal is dropped. (Name contains "delivery" → also runs in the
    `-k delivery` CI job; driven via asyncio.run, no pytest-asyncio needed.)
  • test_billing_webhook_lifecycle  — the real RazorpayBillingService webhook path
    payment.captured → tier=paid, charged.failed → grace_period, cancelled →
    tier=trial (HMAC-signed, B-CMP-2 audit). (Name contains "billing" → runs in the
    `-k billing` CI job.)
  • test_trial_expiry_hard_gate     — a trial whose window closed 8 days ago
    resolves to trial_expired in the real TierGuard and is denied all access.
  • test_daily_cap_enforcement      — 25 qualifying signals to one subscriber yield
    exactly 20 emails (the real PaidAlertEmailer per-subscriber cap).

The LIVE acceptance items (3 real paying subscribers, 5-day delivery monitoring,
≥50% email open rate, Razorpay confirmed in production) CANNOT be automated — they
are a manual operational gate tracked in docs/LAUNCH_CHECKLIST.md and are what the
PAID-phase exit gate (`FLOW: advance`) actually verifies. These tests validate the
software path; they do not assert real-world delivery.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

from services.api.auth.tier_guard import TierGuard
from services.api.billing.razorpay import RazorpayBillingService
from services.delivery.email.paid_alert_emailer import (
    MAX_EMAILS_PER_DAY_PER_SUBSCRIBER,
    PaidAlertEmailer,
)
from services.delivery.paid.pipeline import PaidTierSignalPipeline

WEBHOOK_SECRET = "whsec_e2e"


# ── shared fakes ─────────────────────────────────────────────────────────────


class _FakeVK:
    """Valkey sorted-set fake for the pipeline delay queue."""

    def __init__(self) -> None:
        self.z: dict[str, dict[str, float]] = {}

    def zadd(self, key, mapping):
        self.z.setdefault(key, {}).update(mapping)

    def zrangebyscore(self, key, lo, hi):
        items = self.z.get(key, {})
        return [m for m, s in sorted(items.items(), key=lambda kv: kv[1]) if lo <= s <= hi]

    def zremrangebyscore(self, key, lo, hi):
        items = self.z.get(key, {})
        for m in [m for m, s in items.items() if lo <= s <= hi]:
            del items[m]


class _RecEmail:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def process_enriched_event(self, event: dict) -> None:
        self.events.append(event)


class _RecTelegram:
    def __init__(self) -> None:
        self.paid: list[dict] = []
        self.public: list[dict] = []

    async def post_to_paid_channel(self, event: dict) -> bool:
        self.paid.append(event)
        return True

    async def post_to_public_channel(self, event: dict) -> bool:
        self.public.append(event)
        return True


def _enriched(**over) -> dict:
    base = {
        "signal_type": "OI_SPIKE",
        "symbol": "NIFTY",
        "confidence": 78,
        "source": "kite",
        "tier_min": 1,
        "narrative": "OI rose by 5,00,000 lots at the 22000 CE strike.",
    }
    base.update(over)
    return base


# ── full signal-delivery path ─────────────────────────────────────────────────


def test_full_signal_delivery_path():
    clock = {"t": 1000.0}
    vk, email, tg = _FakeVK(), _RecEmail(), _RecTelegram()
    pipe = PaidTierSignalPipeline(vk, email, tg, universe=["NIFTY"], now=lambda: clock["t"])

    # a qualifying signal is queued, then delivered after the 15-min delay
    assert pipe.ingest_from_enriched(_enriched()) is True
    assert asyncio.run(pipe.drain_delay_queue()) == 0  # not yet due
    clock["t"] += 900
    assert asyncio.run(pipe.drain_delay_queue()) == 1

    # reached the paid email engine AND the paid Telegram channel — never public
    assert len(email.events) == 1
    assert len(tg.paid) == 1
    assert tg.public == []  # paid-only gate: the pipeline never posts to public

    # a founder-only signal (tier_min=0) is dropped before the queue (BUG-20: founder-only
    # is tier_min=0, not 2 — trial-grade tier_min=2 is delivered to paid).
    assert pipe.ingest_from_enriched(_enriched(tier_min=0)) is False
    assert pipe.ingest_from_enriched(_enriched(tier_min=2)) is True


# ── billing webhook lifecycle ──────────────────────────────────────────────────


def _sign(payload: bytes) -> str:
    return hmac.new(WEBHOOK_SECRET.encode(), payload, hashlib.sha256).hexdigest()


def _billing_conn(fetchone):
    cur = MagicMock()
    cur.fetchone.return_value = fetchone
    conn = MagicMock()
    conn.cursor.return_value = cur
    return conn, cur


def _sql(cur) -> str:
    return " ".join(c.args[0] for c in cur.execute.call_args_list)


def test_billing_webhook_lifecycle():
    # 1. payment.captured → subscription active + tier=paid + audit insert
    conn, cur = _billing_conn((1, "u-e2e", "buyer@x.com"))
    telegram = MagicMock()
    telegram.add_subscriber_to_paid_channel = AsyncMock(return_value="https://t.me/+inv")
    svc = RazorpayBillingService(
        conn, telegram_manager=telegram, webhook_secret=WEBHOOK_SECRET
    )
    payload = json.dumps(
        {"event": "payment.captured",
         "payload": {"payment": {"entity": {"subscription_id": "sub_e2e"}}}}
    ).encode()
    asyncio.run(svc.handle_webhook(payload, _sign(payload)))
    sql = _sql(cur)
    assert "UPDATE subscriptions SET status='active'" in sql
    assert "UPDATE users SET tier='paid'" in sql
    assert "INSERT INTO audit_log" in sql

    # 2. charged.failed → grace_period (NOT cancelled)
    conn, cur = _billing_conn((2, "u-e2e", "buyer@x.com"))
    svc = RazorpayBillingService(conn, webhook_secret=WEBHOOK_SECRET)
    payload = json.dumps(
        {"event": "subscription.charged.failed",
         "payload": {"subscription": {"entity": {"id": "sub_e2e"}}}}
    ).encode()
    asyncio.run(svc.handle_webhook(payload, _sign(payload)))
    sql = _sql(cur)
    assert "status='grace_period'" in sql and "status='cancelled'" not in sql

    # 3. cancelled → tier downgraded to trial
    conn, cur = _billing_conn((3, "u-e2e", "buyer@x.com"))
    svc = RazorpayBillingService(conn, webhook_secret=WEBHOOK_SECRET)
    payload = json.dumps(
        {"event": "subscription.cancelled",
         "payload": {"subscription": {"entity": {"id": "sub_e2e"}}}}
    ).encode()
    asyncio.run(svc.handle_webhook(payload, _sign(payload)))
    assert "UPDATE users SET tier='trial'" in _sql(cur)


# ── trial-expiry hard gate ──────────────────────────────────────────────────────


class _ExpiredTrialCursor:
    def __init__(self) -> None:
        self._r = None

    def execute(self, sql, params=None):
        s = " ".join(sql.split())
        if s.startswith("SELECT tier, trial_expires_at FROM users"):
            # trial window closed 8 days ago
            self._r = ("trial", datetime.now(timezone.utc) - timedelta(days=8))
        elif s.startswith("SELECT 1 FROM subscriptions"):
            self._r = None

    def fetchone(self):
        return self._r


class _ExpiredTrialDb:
    def cursor(self):
        return _ExpiredTrialCursor()


def test_trial_expiry_hard_gate():
    guard = TierGuard(_ExpiredTrialDb())
    assert guard.get_user_tier("u_trial") == "trial_expired"
    # below paid → route gate would 403; per-signal gate denies everything
    assert guard.meets_tier("trial_expired", "paid") is False
    assert guard.can_access_signal(
        "u_trial", {"tier_min": 1, "confidence": 90, "signal_type": "OI_SPIKE"}
    ) is False


# ── per-subscriber daily cap ────────────────────────────────────────────────────


class _OneSubPg:
    """Returns exactly one matching active paid subscriber for every query."""

    class _Cur:
        def execute(self, sql, params=None):
            pass

        def fetchall(self):
            return [(1, "paid@example.com", [], [], 60)]

    def cursor(self):
        return self._Cur()

    def commit(self):
        pass


class _DailyVK:
    def __init__(self) -> None:
        self.kv: dict[str, int] = {}

    def get(self, k):
        return self.kv.get(k)

    def incr(self, k):
        self.kv[k] = int(self.kv.get(k, 0)) + 1
        return self.kv[k]

    def expire(self, k, ttl):
        pass


def test_daily_cap_enforcement():
    listmonk = MagicMock()
    listmonk.send_transactional.return_value = True
    emailer = PaidAlertEmailer(listmonk, _OneSubPg(), _DailyVK())

    for _ in range(25):
        emailer.process_enriched_event(_enriched())

    # exactly 20 emails delivered; the 21st..25th hit the per-subscriber cap
    assert listmonk.send_transactional.call_count == MAX_EMAILS_PER_DAY_PER_SUBSCRIBER == 20
