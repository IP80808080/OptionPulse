"""
FE1.1 — Authentik SSO route tests (fastapi).

`fastapi` is absent from the auth CI image, so this module is skipped there via the
module-level `pytest.importorskip` (it runs locally / in a venv with FastAPI; the
filename matches the `find tests/ -name test_auth*` run-guard). Covers the BFF flow:
`/auth/login` redirect + PKCE flow cookie, `/auth/callback` state-CSRF + code exchange
+ user upsert + session cookie, `/auth/me` server-derived tier, `/auth/logout`, a
forged-state rejection, and the signed-session → principal resolution.
"""
from __future__ import annotations

import urllib.parse
from types import SimpleNamespace

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import APIRouter, Depends  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from services.api.app import create_app  # noqa: E402
from services.api.auth.models import OIDCTokenData  # noqa: E402
from services.api.auth.routes import create_auth_router  # noqa: E402
from services.api.auth.session_user import (  # noqa: E402
    make_get_session_user,
    sign_session,
)
from services.api.auth.tier_guard import TierGuard  # noqa: E402

_SECRET = "unit-test-session-secret"
_ORIGIN = "https://dash.optionpulse.in"
_REDIRECT = "http://localhost:8000/auth/callback"


# ── fakes ───────────────────────────────────────────────────────────────────────
class _FakeAuthentik:
    def __init__(self) -> None:
        self.last_state = None
        self.last_verifier = None

    def generate_state(self) -> str:
        return "state-" + "x" * 28

    def authorization_url(self, state, redirect_uri, code_challenge=None) -> str:
        self.last_state = state
        return f"https://authentik.test/application/o/authorize/?state={state}&cc={code_challenge}"

    def exchange_code(self, code, redirect_uri, code_verifier=None):
        self.last_verifier = code_verifier
        return SimpleNamespace(access_token="at_" + code, id_token="it", token_type="Bearer", expires_in=3600)

    def userinfo(self, access_token):
        return OIDCTokenData(sub="user-42", email="u@x.in", preferred_username="u42", groups=[])


class _FakeSessionStore:
    def __init__(self) -> None:
        self.upserted = None

    def upsert_user(self, user) -> None:
        self.upserted = user


class _TierCursor:
    def __init__(self, tier):
        self._tier, self._r = tier, None

    def execute(self, sql, params=None):
        s = " ".join(sql.split())
        if s.startswith("SELECT tier, trial_expires_at FROM users"):
            self._r = (self._tier, None)
        elif s.startswith("SELECT 1 FROM subscriptions"):
            self._r = (1,) if self._tier == "paid" else None

    def fetchone(self):
        return self._r


class _TierDb:
    def __init__(self, tier="paid"):
        self._tier = tier

    def cursor(self):
        return _TierCursor(self._tier)

    def commit(self):
        pass


def _build(get_current_user=None, tier="paid"):
    authentik = _FakeAuthentik()
    store = _FakeSessionStore()
    guard = TierGuard(_TierDb(tier))
    gcu = get_current_user or (lambda: SimpleNamespace(user_id="user-42"))
    router = create_auth_router(
        authentik,
        store,
        guard,
        gcu,
        redirect_uri=_REDIRECT,
        session_secret=_SECRET,
        cookie_secure=False,  # TestClient is http
    )
    app = create_app([router], cors_origins=[_ORIGIN])
    return app, authentik, store


# ── tests ───────────────────────────────────────────────────────────────────────
def test_login_redirects_to_authentik_and_sets_flow_cookie():
    app, authentik, _ = _build()
    client = TestClient(app)
    resp = client.get("/auth/login", follow_redirects=False)
    assert resp.status_code == 307
    assert "authentik.test" in resp.headers["location"]
    assert "cc=" in resp.headers["location"]  # PKCE challenge present
    assert "op_oauth" in resp.cookies or "op_oauth" in resp.headers.get("set-cookie", "")


def test_callback_exchanges_code_upserts_user_and_sets_session():
    app, authentik, store = _build()
    client = TestClient(app)
    client.get("/auth/login", follow_redirects=False)  # seeds the op_oauth flow cookie
    state = authentik.last_state
    resp = client.get(f"/auth/callback?code=abc&state={urllib.parse.quote(state)}", follow_redirects=False)
    assert resp.status_code == 307
    assert store.upserted is not None and store.upserted.user_id == "user-42"
    assert authentik.last_verifier  # PKCE verifier was sent server-side
    assert "op_session" in resp.headers.get("set-cookie", "")


def test_callback_rejects_forged_state():
    app, _, _ = _build()
    client = TestClient(app)
    resp = client.get("/auth/callback?code=abc&state=not-the-real-state", follow_redirects=False)
    assert resp.status_code == 400


def test_me_returns_server_derived_tier():
    app, _, _ = _build(get_current_user=lambda: SimpleNamespace(user_id="user-42"), tier="paid")
    client = TestClient(app)
    body = client.get("/auth/me").json()
    assert body == {"user_id": "user-42", "tier": "paid"}


def test_logout_returns_204_and_clears_cookie():
    app, _, _ = _build()
    client = TestClient(app)
    resp = client.post("/auth/logout")
    assert resp.status_code == 204
    assert "op_session" in resp.headers.get("set-cookie", "")


def test_session_cookie_resolves_to_principal():
    get_session_user = make_get_session_user(_SECRET)
    r = APIRouter()

    @r.get("/whoami")
    def whoami(u=Depends(get_session_user)):
        return {"u": None if u is None else u.user_id}

    client = TestClient(create_app([r], cors_origins=[_ORIGIN]))
    assert client.get("/whoami").json() == {"u": None}  # no cookie → anon
    client.cookies.set("op_session", sign_session("user-9", _SECRET))
    assert client.get("/whoami").json() == {"u": "user-9"}
