"""
Unit tests for P3.4 — Razorpay subscription lifecycle (services/api/billing/razorpay.py).

CI note: the `-k billing` job installs no pytest-asyncio, so every test here is a
SYNC function; async handlers are driven via asyncio.run() (same pattern as the
delivery tests). The `tests/billing/__init__.py` package makes "billing" a parent
keyword so these items are collected by `-k billing`.

Covers:
- HMAC webhook signature verification (valid + invalid → InvalidWebhookSignature)
- on_payment_captured → subscriptions active, users.tier='paid', audit insert, telegram add
- on_charge_failed → subscriptions grace_period (not cancelled), audit insert
- on_subscription_cancelled → users.tier='trial', telegram remove from notes id
- create_subscription → persists 'pending', returns razorpay payment_link
- audit_log is only ever INSERTed across the full lifecycle (B-CMP-2)
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from services.api.billing.razorpay import (
    GRACE_PERIOD_DAYS,
    InvalidWebhookSignature,
    RazorpayBillingService,
)

WEBHOOK_SECRET = "whsec_test"


# ── helpers ──────────────────────────────────────────────────────────────────────

def _conn(fetchone=None):
    cur = MagicMock()
    cur.fetchone.return_value = fetchone
    conn = MagicMock()
    conn.cursor.return_value = cur
    return conn, cur


def _service(conn, telegram=None, client=None):
    return RazorpayBillingService(
        conn,
        telegram_manager=telegram,
        webhook_secret=WEBHOOK_SECRET,
        client=client,
    )


def _sign(payload: bytes) -> str:
    return hmac.new(WEBHOOK_SECRET.encode(), payload, hashlib.sha256).hexdigest()


def _executed_sql(cur) -> list[str]:
    return [c.args[0] for c in cur.execute.call_args_list]


# ── signature verification ────────────────────────────────────────────────────────

def test_verify_signature_valid():
    conn, _ = _conn()
    svc = _service(conn)
    payload = b'{"event":"payment.captured"}'
    assert svc.verify_signature(payload, _sign(payload)) is True


def test_verify_signature_invalid():
    conn, _ = _conn()
    svc = _service(conn)
    assert svc.verify_signature(b'{"x":1}', "deadbeef") is False


def test_handle_webhook_bad_signature_raises():
    conn, _ = _conn()
    svc = _service(conn)
    with pytest.raises(InvalidWebhookSignature):
        asyncio.run(svc.handle_webhook(b'{"event":"payment.captured"}', "bad_sig"))


def test_handle_webhook_unknown_event_is_ignored():
    conn, cur = _conn()
    svc = _service(conn)
    payload = json.dumps({"event": "payment.authorized", "payload": {}}).encode()
    asyncio.run(svc.handle_webhook(payload, _sign(payload)))
    # no DB writes for an unhandled event
    assert _executed_sql(cur) == []


# ── on_payment_captured ───────────────────────────────────────────────────────────

def _payment_event(sub_id="sub_x"):
    payload = {
        "event": "payment.captured",
        "payload": {"payment": {"entity": {"subscription_id": sub_id}}},
    }
    return json.dumps(payload).encode()


def test_payment_captured_activates_tier_and_audits():
    conn, cur = _conn(fetchone=(1, "u-1", "paid@x.com"))
    telegram = MagicMock()
    telegram.add_subscriber_to_paid_channel = AsyncMock(return_value="https://t.me/+inv")
    svc = _service(conn, telegram=telegram)
    payload = _payment_event()
    asyncio.run(svc.handle_webhook(payload, _sign(payload)))

    sql = " ".join(_executed_sql(cur))
    assert "UPDATE subscriptions SET status='active'" in sql
    assert "UPDATE users SET tier='paid'" in sql
    assert "INSERT INTO audit_log" in sql
    telegram.add_subscriber_to_paid_channel.assert_awaited_once_with("paid@x.com")


def test_payment_captured_unknown_subscription_noops():
    conn, cur = _conn(fetchone=None)
    telegram = MagicMock()
    telegram.add_subscriber_to_paid_channel = AsyncMock()
    svc = _service(conn, telegram=telegram)
    payload = _payment_event("sub_missing")
    asyncio.run(svc.handle_webhook(payload, _sign(payload)))

    sql = " ".join(_executed_sql(cur))
    assert "UPDATE users" not in sql
    telegram.add_subscriber_to_paid_channel.assert_not_awaited()


# ── on_charge_failed ──────────────────────────────────────────────────────────────

def test_charge_failed_sets_grace_period_not_cancelled():
    conn, cur = _conn(fetchone=(2, "u-2", "g@x.com"))
    svc = _service(conn)
    payload = json.dumps(
        {
            "event": "subscription.charged.failed",
            "payload": {"subscription": {"entity": {"id": "sub_g"}}},
        }
    ).encode()
    asyncio.run(svc.handle_webhook(payload, _sign(payload)))

    sql = " ".join(_executed_sql(cur))
    assert "status='grace_period'" in sql
    assert "status='cancelled'" not in sql
    assert "INSERT INTO audit_log" in sql
    assert GRACE_PERIOD_DAYS == 3


# ── on_subscription_cancelled ─────────────────────────────────────────────────────

def test_cancelled_downgrades_tier_and_removes_from_telegram():
    conn, cur = _conn(fetchone=(3, "u-3", "c@x.com"))
    telegram = MagicMock()
    telegram.remove_subscriber_from_paid_channel = AsyncMock()
    svc = _service(conn, telegram=telegram)
    payload = json.dumps(
        {
            "event": "subscription.cancelled",
            "payload": {
                "subscription": {
                    "entity": {"id": "sub_c", "notes": {"telegram_user_id": "555"}}
                }
            },
        }
    ).encode()
    asyncio.run(svc.handle_webhook(payload, _sign(payload)))

    sql = " ".join(_executed_sql(cur))
    assert "UPDATE subscriptions SET status='cancelled'" in sql
    assert "UPDATE users SET tier='trial'" in sql
    telegram.remove_subscriber_from_paid_channel.assert_awaited_once_with(555)


def test_cancelled_without_telegram_id_skips_removal():
    conn, _ = _conn(fetchone=(4, "u-4", "c@x.com"))
    telegram = MagicMock()
    telegram.remove_subscriber_from_paid_channel = AsyncMock()
    svc = _service(conn, telegram=telegram)
    payload = json.dumps(
        {
            "event": "subscription.cancelled",
            "payload": {"subscription": {"entity": {"id": "sub_c"}}},
        }
    ).encode()
    asyncio.run(svc.handle_webhook(payload, _sign(payload)))
    telegram.remove_subscriber_from_paid_channel.assert_not_awaited()


# ── create_subscription ───────────────────────────────────────────────────────────

def test_create_subscription_returns_payment_link():
    conn, cur = _conn(fetchone=("buyer@x.com",))
    client = MagicMock()
    client.plan.create.return_value = {"id": "plan_123"}
    client.subscription.create.return_value = {
        "id": "sub_new",
        "short_url": "https://rzp.io/i/abc",
    }
    svc = _service(conn, client=client)
    result = svc.create_subscription("u-9", "monthly")

    assert result == {"subscription_id": "sub_new", "payment_link": "https://rzp.io/i/abc"}
    sql = " ".join(_executed_sql(cur))
    assert "INSERT INTO subscriptions" in sql
    assert "'pending'" in sql
    assert "INSERT INTO audit_log" in sql


def test_create_subscription_rejects_unknown_plan():
    conn, _ = _conn()
    svc = _service(conn, client=MagicMock())
    with pytest.raises(ValueError):
        svc.create_subscription("u-9", "lifetime")


# ── B-CMP-2: audit_log is append-only ─────────────────────────────────────────────

def test_audit_log_only_ever_inserted():
    """Across the full lifecycle, no statement may UPDATE/DELETE audit_log."""
    conn, cur = _conn(fetchone=(1, "u-1", "a@x.com"))
    svc = _service(conn)
    for payload in (
        _payment_event(),
        json.dumps(
            {
                "event": "subscription.cancelled",
                "payload": {"subscription": {"entity": {"id": "s"}}},
            }
        ).encode(),
    ):
        asyncio.run(svc.handle_webhook(payload, _sign(payload)))

    for stmt in _executed_sql(cur):
        if "audit_log" in stmt:
            assert stmt.strip().upper().startswith("INSERT"), stmt
