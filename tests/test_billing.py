"""
Unit tests for S3.2 — Stripe billing tiers + subscriber-status gating.

Covers:
- SubscriberStatus / Tier model values
- SubscriberGate: nonpro, pro, free, unknown user, DB error (fail-closed)
- ComplianceStore: record_attestation inserts, audit inserts
- Append-only invariant: ComplianceStore must expose no UPDATE/DELETE methods (B-CMP-2)
- StripeClient.handle_webhook: subscription created/updated/deleted/paused → attestation
- FilterStore: save / get / delete round-trip
"""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from services.api.billing.config import BillingConfig
from services.api.billing.gating import SubscriberGate
from services.api.billing.models import (
    CheckoutResult,
    StatusAttestation,
    SubscriberStatus,
    Tier,
    TIER_OPRA_STATUS,
)
from services.api.billing.persistence import ComplianceStore
from services.api.billing.stripe_client import StripeClient
from services.api.billing.filter_store import FilterStore


# ── helpers ────────────────────────────────────────────────────────────────────

def _conn(fetchone=None, fetchall=None):
    cur = MagicMock()
    cur.fetchone.return_value = fetchone
    cur.fetchall.return_value = fetchall or []
    conn = MagicMock()
    conn.cursor.return_value = cur
    return conn


def _cfg(**kwargs):
    defaults = dict(
        stripe_secret_key="sk_test_x",
        stripe_webhook_secret="whsec_x",
        stripe_retail_price_id="price_retail",
        stripe_whale_price_id="price_whale",
        postgres_dsn="postgresql://localhost/test",
    )
    defaults.update(kwargs)
    return BillingConfig(**defaults)


# ── SubscriberStatus / Tier values ─────────────────────────────────────────────

def test_status_values():
    assert SubscriberStatus.FREE == "free"
    assert SubscriberStatus.NONPRO == "nonpro"
    assert SubscriberStatus.PRO == "pro"


def test_tier_values():
    assert Tier.FREE == "free"
    assert Tier.RETAIL == "retail"
    assert Tier.WHALE == "whale"


def test_tier_opra_mapping():
    assert TIER_OPRA_STATUS[Tier.FREE] == SubscriberStatus.FREE
    assert TIER_OPRA_STATUS[Tier.RETAIL] == SubscriberStatus.NONPRO
    assert TIER_OPRA_STATUS[Tier.WHALE] == SubscriberStatus.PRO


# ── SubscriberGate ─────────────────────────────────────────────────────────────

def test_gate_unknown_user_returns_free():
    gate = SubscriberGate(_conn(fetchone=None))
    assert gate.check("unknown") == SubscriberStatus.FREE
    assert not gate.is_subscriber("unknown")


def test_gate_nonpro_user():
    gate = SubscriberGate(_conn(fetchone=("nonpro",)))
    assert gate.check("u1") == SubscriberStatus.NONPRO
    assert gate.is_subscriber("u1")
    assert gate.is_nonpro("u1")
    assert not gate.is_pro("u1")


def test_gate_pro_user():
    gate = SubscriberGate(_conn(fetchone=("pro",)))
    assert gate.check("u2") == SubscriberStatus.PRO
    assert gate.is_subscriber("u2")
    assert gate.is_pro("u2")
    assert not gate.is_nonpro("u2")


def test_gate_free_subscription():
    gate = SubscriberGate(_conn(fetchone=("free",)))
    assert gate.check("u3") == SubscriberStatus.FREE
    assert not gate.is_subscriber("u3")


def test_gate_db_error_fails_closed():
    conn = MagicMock()
    conn.cursor.side_effect = RuntimeError("db down")
    gate = SubscriberGate(conn)
    assert gate.check("any") == SubscriberStatus.FREE


def test_gate_invalid_status_fails_closed():
    gate = SubscriberGate(_conn(fetchone=("invalid_status",)))
    assert gate.check("u4") == SubscriberStatus.FREE


# ── ComplianceStore — append-only (B-CMP-2) ───────────────────────────────────

def test_record_attestation_inserts():
    conn = _conn()
    store = ComplianceStore(conn)
    att = StatusAttestation(
        user_id="u-1",
        status=SubscriberStatus.NONPRO,
        source="stripe_webhook",
        stripe_customer_id="cus_abc",
    )
    store.record_attestation(att)
    conn.cursor().execute.assert_called_once()
    conn.commit.assert_called_once()


def test_audit_inserts():
    conn = _conn()
    store = ComplianceStore(conn)
    store.audit("subscription.created", user_id="u-1", actor="stripe")
    conn.cursor().execute.assert_called_once()
    conn.commit.assert_called_once()


def test_attestation_append_only_no_update_delete_methods():
    """ComplianceStore must have no UPDATE/DELETE methods — B-CMP-2."""
    forbidden_words = ("update", "delete", "remove", "truncate", "modify", "edit")
    bad = [
        m for m in dir(ComplianceStore)
        if not m.startswith("_") and any(w in m.lower() for w in forbidden_words)
    ]
    assert bad == [], f"B-CMP-2 violation: ComplianceStore exposes mutable methods: {bad}"


def test_attestation_defaults():
    att = StatusAttestation(user_id="u", status=SubscriberStatus.FREE, source="signup")
    assert att.stripe_customer_id == ""
    assert att.metadata == {}


# ── StripeClient.handle_webhook ────────────────────────────────────────────────

def _make_webhook_event(etype, sub_status="active", tier="retail", user_id="u-42"):
    return {
        "type": etype,
        "data": {
            "object": {
                "id": "sub_test",
                "customer": "cus_test",
                "status": sub_status,
                "metadata": {"user_id": user_id, "tier": tier},
            }
        },
    }


def _stripe_module(event):
    mod = MagicMock()
    mod.Webhook.construct_event.return_value = event
    return mod


def test_webhook_subscription_created_active_nonpro():
    event = _make_webhook_event("customer.subscription.created", sub_status="active", tier="retail")
    client = StripeClient(_cfg())
    with patch.object(client, "_stripe", return_value=_stripe_module(event)):
        att = client.handle_webhook(b"payload", "sig")
    assert att is not None
    assert att.status == SubscriberStatus.NONPRO
    assert att.user_id == "u-42"
    assert att.source == "stripe_webhook"


def test_webhook_subscription_created_active_pro():
    event = _make_webhook_event("customer.subscription.created", sub_status="active", tier="whale")
    client = StripeClient(_cfg())
    with patch.object(client, "_stripe", return_value=_stripe_module(event)):
        att = client.handle_webhook(b"payload", "sig")
    assert att is not None
    assert att.status == SubscriberStatus.PRO


def test_webhook_subscription_trialing_is_active():
    event = _make_webhook_event("customer.subscription.updated", sub_status="trialing")
    client = StripeClient(_cfg())
    with patch.object(client, "_stripe", return_value=_stripe_module(event)):
        att = client.handle_webhook(b"payload", "sig")
    assert att is not None
    assert att.status == SubscriberStatus.NONPRO


def test_webhook_subscription_canceled_returns_free():
    event = _make_webhook_event("customer.subscription.updated", sub_status="canceled")
    client = StripeClient(_cfg())
    with patch.object(client, "_stripe", return_value=_stripe_module(event)):
        att = client.handle_webhook(b"payload", "sig")
    assert att is not None
    assert att.status == SubscriberStatus.FREE


def test_webhook_subscription_deleted_returns_free():
    event = _make_webhook_event("customer.subscription.deleted")
    client = StripeClient(_cfg())
    with patch.object(client, "_stripe", return_value=_stripe_module(event)):
        att = client.handle_webhook(b"payload", "sig")
    assert att is not None
    assert att.status == SubscriberStatus.FREE


def test_webhook_subscription_paused_returns_free():
    event = _make_webhook_event("customer.subscription.paused")
    client = StripeClient(_cfg())
    with patch.object(client, "_stripe", return_value=_stripe_module(event)):
        att = client.handle_webhook(b"payload", "sig")
    assert att is not None
    assert att.status == SubscriberStatus.FREE


def test_webhook_unknown_event_returns_none():
    event = _make_webhook_event("invoice.payment_succeeded")
    client = StripeClient(_cfg())
    with patch.object(client, "_stripe", return_value=_stripe_module(event)):
        att = client.handle_webhook(b"payload", "sig")
    assert att is None


def test_webhook_bad_signature_returns_none():
    mod = MagicMock()
    mod.Webhook.construct_event.side_effect = ValueError("bad sig")
    client = StripeClient(_cfg())
    with patch.object(client, "_stripe", return_value=mod):
        att = client.handle_webhook(b"payload", "bad_sig")
    assert att is None


# ── FilterStore ────────────────────────────────────────────────────────────────

def test_filter_store_get_empty():
    store = FilterStore(_conn(fetchall=[]))
    assert store.get_filters("u-1") == []


def test_filter_store_get_returns_dicts():
    cfg = {"filter_id": "f1", "label": "AAPL sweeps", "tickers": ["AAPL"]}
    store = FilterStore(_conn(fetchall=[(json.dumps(cfg),)]))
    result = store.get_filters("u-1")
    assert result == [cfg]


def test_filter_store_save_calls_upsert():
    conn = _conn()
    store = FilterStore(conn)
    store.save_filter("u-1", "f1", {"filter_id": "f1", "label": "test"})
    conn.cursor().execute.assert_called_once()
    conn.commit.assert_called_once()


def test_filter_store_delete_calls_delete():
    conn = _conn()
    store = FilterStore(conn)
    store.delete_filter("u-1", "f1")
    conn.cursor().execute.assert_called_once()
    conn.commit.assert_called_once()


# ── BillingConfig ──────────────────────────────────────────────────────────────

def test_billing_config_from_env(monkeypatch):
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_live_test")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_live")
    monkeypatch.setenv("STRIPE_RETAIL_PRICE_ID", "price_abc")
    monkeypatch.setenv("STRIPE_WHALE_PRICE_ID", "price_xyz")
    cfg = BillingConfig.from_env()
    assert cfg.stripe_secret_key == "sk_live_test"
    assert cfg.stripe_retail_price_id == "price_abc"
    assert cfg.stripe_whale_price_id == "price_xyz"


def test_billing_config_defaults():
    cfg = _cfg()
    assert cfg.postgres_dsn.startswith("postgresql://")
