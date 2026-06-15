"""
TRIAL.1 — trial signup router tests (fastapi).

`fastapi` is absent from the CI images, so the module is skipped there via the
module-level importorskip (runs locally / in a venv). Covers: a fresh email starts
a trial (200 + expiry), a duplicate email → 400.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from services.api.routers.signup import create_signup_router  # noqa: E402


class _FakeOnboarding:
    def __init__(self, duplicate=False) -> None:
        self.duplicate = duplicate
        self.calls = []

    def onboard_new_user(self, email, name):
        self.calls.append((email, name))
        if self.duplicate:
            raise ValueError("Email already registered")
        return {"user_id": "trial_abc", "trial_expires": datetime(2026, 6, 23, tzinfo=timezone.utc)}


def _client(onboarding):
    app = FastAPI()
    app.include_router(create_signup_router(onboarding))
    return TestClient(app)


def test_trial_signup_starts_trial():
    ob = _FakeOnboarding()
    resp = _client(ob).post("/api/v1/signup/trial", json={"email": "asha@example.com", "name": "Asha"})
    assert resp.status_code == 200
    assert resp.json()["message"] == "Trial started"
    assert "2026-06-23" in resp.json()["expires"]
    assert ob.calls == [("asha@example.com", "Asha")]


def test_duplicate_email_returns_400():
    resp = _client(_FakeOnboarding(duplicate=True)).post(
        "/api/v1/signup/trial", json={"email": "dupe@example.com", "name": "Dupe"}
    )
    assert resp.status_code == 400
    assert "already registered" in resp.json()["detail"]
