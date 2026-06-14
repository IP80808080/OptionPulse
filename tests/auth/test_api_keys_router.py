"""
P3.6 — API-key router + dependency tests (fastapi).

`fastapi` is absent from the auth CI image, so this whole module is skipped there via
the module-level `pytest.importorskip` (it runs locally with FastAPI installed). It is
still collected by `-k auth` because `tests/auth/` is a package — the importorskip just
turns it into a skip in CI, exactly like `test_signals_router.py`.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import APIRouter, Depends, FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from services.api.auth.api_keys import ApiKeyIdentity  # noqa: E402
from services.api.auth.tier_guard import TierGuard  # noqa: E402
from services.api.dependencies import make_get_current_user  # noqa: E402
from services.api.routers.api_keys import create_api_keys_router  # noqa: E402


# ── fakes ─────────────────────────────────────────────────────────────────────────
class _FakeManager:
    def __init__(self, count=0, revoke_result=True) -> None:
        self.count = count
        self.revoke_result = revoke_result
        self.generated = []

    def active_key_count(self, user_id):
        return self.count

    def generate_api_key(self, user_id, tier):
        self.generated.append((user_id, tier))
        return "RAW-KEY-XYZ"

    def revoke_api_key(self, key_id, user_id):
        return self.revoke_result

    def verify_api_key(self, raw):
        if raw == "valid":
            return {"id": 1, "user_id": "u_api", "tier": "paid"}
        return None

    def check_rate_limit(self, user_id, tier):
        return True


class _TierCursor:
    def __init__(self, tier) -> None:
        self._tier = tier
        self._r = None

    def execute(self, sql, params):
        s = " ".join(sql.split())
        if s.startswith("SELECT tier, trial_expires_at FROM users"):
            self._r = (self._tier, None)
        elif s.startswith("SELECT 1 FROM subscriptions"):
            self._r = (1,) if self._tier == "paid" else None

    def fetchone(self):
        return self._r


class _TierDb:
    def __init__(self, tier="paid") -> None:
        self._tier = tier

    def cursor(self):
        return _TierCursor(self._tier)

    def commit(self):
        pass


def _paid_user():
    return ApiKeyIdentity(user_id="u_paid", tier="paid")


def _build_app(manager, tier="paid", current_user=_paid_user):
    guard = TierGuard(_TierDb(tier))
    app = FastAPI()
    app.include_router(create_api_keys_router(manager, guard, current_user))
    return TestClient(app)


# ── router: create ────────────────────────────────────────────────────────────────
def test_post_creates_key_for_paid_user():
    mgr = _FakeManager(count=0)
    resp = _build_app(mgr).post("/api/v1/keys")
    assert resp.status_code == 200
    body = resp.json()
    assert body["api_key"] == "RAW-KEY-XYZ"
    assert "cannot be shown again" in body["warning"]
    assert mgr.generated == [("u_paid", "paid")]


def test_post_returns_400_when_three_active_keys():
    mgr = _FakeManager(count=3)
    resp = _build_app(mgr).post("/api/v1/keys")
    assert resp.status_code == 400
    assert mgr.generated == []  # never minted a 4th


def test_post_forbidden_for_trial_user():
    # require_tier("paid") must 403 a trial principal
    resp = _build_app(_FakeManager(), tier="trial").post("/api/v1/keys")
    assert resp.status_code == 403


# ── router: revoke ────────────────────────────────────────────────────────────────
def test_delete_revokes_own_key():
    resp = _build_app(_FakeManager(revoke_result=True)).delete("/api/v1/keys/5")
    assert resp.status_code == 200
    assert resp.json() == {"revoked": True}


def test_delete_returns_404_for_other_users_key():
    resp = _build_app(_FakeManager(revoke_result=False)).delete("/api/v1/keys/5")
    assert resp.status_code == 404


# ── dependency combiner: prefer session over API key ──────────────────────────────
def _app_with_combiner(get_session_user):
    mgr = _FakeManager()
    dep = make_get_current_user(mgr, get_session_user)
    app = FastAPI()
    router = APIRouter()

    @router.get("/whoami")
    async def whoami(user=Depends(dep)):
        return {"user_id": user.user_id, "tier": user.tier}

    app.include_router(router)
    return TestClient(app)


def test_get_current_user_prefers_session_over_api_key():
    session = lambda: SimpleNamespace(user_id="u_session", tier="paid")  # noqa: E731
    client = _app_with_combiner(session)
    # both a session AND a valid API key are present — session must win
    resp = client.get("/whoami", headers={"X-Api-Key": "valid"})
    assert resp.status_code == 200
    assert resp.json()["user_id"] == "u_session"


def test_get_current_user_falls_back_to_api_key_without_session():
    client = _app_with_combiner(lambda: None)
    resp = client.get("/whoami", headers={"X-Api-Key": "valid"})
    assert resp.status_code == 200
    assert resp.json()["user_id"] == "u_api"


def test_get_current_user_401_without_session_or_key():
    client = _app_with_combiner(lambda: None)
    assert client.get("/whoami").status_code == 401
