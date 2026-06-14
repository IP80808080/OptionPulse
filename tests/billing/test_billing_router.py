"""
Router tests for P3.4 — /billing endpoints (services/api/routers/billing.py).

fastapi is not installed in the billing CI image, so the whole module is guarded
by pytest.importorskip("fastapi"); these run locally (where fastapi is present)
and skip cleanly in CI. The service is faked — router wiring + the 401 webhook
path are what is under test here; the lifecycle logic is covered in test_razorpay.
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from services.api.billing.razorpay import InvalidWebhookSignature  # noqa: E402
from services.api.routers.billing import create_billing_router  # noqa: E402


def _client(service):
    def fake_user():
        return SimpleNamespace(user_id="u-1")

    app = FastAPI()
    app.include_router(create_billing_router(service, fake_user))
    return TestClient(app)


def test_subscribe_returns_payment_link():
    service = MagicMock()
    service.create_subscription.return_value = {
        "subscription_id": "sub_1",
        "payment_link": "https://rzp.io/i/xyz",
    }
    resp = _client(service).post("/billing/subscribe/monthly")
    assert resp.status_code == 200
    body = resp.json()
    assert body["payment_link"] == "https://rzp.io/i/xyz"
    assert "razorpay.com" in body["payment_link"] or "rzp.io" in body["payment_link"]
    service.create_subscription.assert_called_once_with("u-1", "monthly")


def test_webhook_valid_signature_returns_200():
    service = MagicMock()
    service.handle_webhook = AsyncMock(return_value=None)
    resp = _client(service).post(
        "/billing/webhooks/razorpay",
        content=b'{"event":"payment.captured"}',
        headers={"X-Razorpay-Signature": "goodsig"},
    )
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_webhook_invalid_signature_returns_401():
    service = MagicMock()
    service.handle_webhook = AsyncMock(side_effect=InvalidWebhookSignature())
    resp = _client(service).post(
        "/billing/webhooks/razorpay",
        content=b'{"event":"payment.captured"}',
        headers={"X-Razorpay-Signature": "badsig"},
    )
    assert resp.status_code == 401


def test_subscription_status_returns_tier():
    service = MagicMock()
    service.subscription_status.return_value = {
        "tier": "paid",
        "status": "active",
        "next_billing": None,
    }
    resp = _client(service).get("/billing/subscription/status")
    assert resp.status_code == 200
    assert resp.json()["tier"] == "paid"
