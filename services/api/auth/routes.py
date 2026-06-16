"""
Authentik SSO HTTP routes (FE1.1) — the OIDC Authorization-Code + PKCE flow that
drives the dashboard's browser session via a Backend-for-Frontend (BFF).

  GET  /auth/login     → redirect to Authentik (CSRF `state` + PKCE challenge); sets a
                         short-lived signed flow cookie holding `state` + `code_verifier`
  GET  /auth/callback  → verify `state`, exchange the code server-side (PKCE verifier),
                         fetch userinfo, upsert the user, set the signed session cookie
                         (httpOnly/Secure/SameSite), redirect to the dashboard
  POST /auth/logout    → clear the session cookie
  GET  /auth/me        → the current principal + the server-derived tier (TierGuard)

Security (B-SEC-1): the client_secret, the access/ID tokens, and the PKCE verifier
NEVER reach the browser — the verifier lives only in the signed httpOnly flow cookie
and the tokens stay server-side during the exchange; the browser holds only the opaque
signed session cookie. Tier (B-CMP-3) is ALWAYS derived server-side from the DB via
`TierGuard`, never trusted from a client value or an Authentik claim.

`fastapi` is imported at module top (absent from the auth CI image) so the router test
is guarded by `pytest.importorskip("fastapi")`. A factory injects every backend so the
router is testable with FastAPI's TestClient and fakes.
"""
from __future__ import annotations

import base64
import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from services.api.auth.authentik_client import AuthentikClient
from services.api.auth.models import AuthUser
from services.api.auth.session import SessionStore
from services.api.auth.session_user import sign_blob, sign_session, verify_blob
from services.api.auth.tier_guard import TierGuard

_FLOW_COOKIE = "op_oauth"
_FLOW_MAX_AGE_S = 600  # 10 min to complete the login round-trip


def _pkce_challenge(verifier: str) -> str:
    """S256 PKCE code challenge for a verifier (base64url-no-pad of its SHA-256)."""
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def create_auth_router(
    authentik: AuthentikClient,
    session_store: SessionStore,
    tier_guard: TierGuard,
    get_current_user,
    *,
    redirect_uri: str,
    session_secret: str,
    session_cookie: str = "op_session",
    dashboard_url: str = "/",
    cookie_secure: bool = True,
    session_max_age_s: int = 60 * 60 * 8,  # 8h
) -> APIRouter:
    router = APIRouter(prefix="/auth", tags=["auth"])

    def _set_cookie(resp: Response, name: str, value: str, max_age: int) -> None:
        resp.set_cookie(
            key=name,
            value=value,
            max_age=max_age,
            httponly=True,
            secure=cookie_secure,
            samesite="lax",
            path="/",
        )

    @router.get("/login")
    def login() -> RedirectResponse:
        state = authentik.generate_state()
        verifier = secrets.token_urlsafe(64)
        url = authentik.authorization_url(
            state=state,
            redirect_uri=redirect_uri,
            code_challenge=_pkce_challenge(verifier),
        )
        resp = RedirectResponse(url, status_code=307)
        _set_cookie(
            resp,
            _FLOW_COOKIE,
            sign_blob({"state": state, "cv": verifier}, session_secret),
            _FLOW_MAX_AGE_S,
        )
        return resp

    @router.get("/callback")
    def callback(request: Request, code: str = "", state: str = "") -> RedirectResponse:
        flow = verify_blob(
            request.cookies.get(_FLOW_COOKIE), session_secret, max_age_s=_FLOW_MAX_AGE_S
        )
        if (
            not flow
            or not code
            or not state
            or not secrets.compare_digest(state, str(flow.get("state", "")))
        ):
            raise HTTPException(status_code=400, detail="Invalid OAuth state")
        tokens = authentik.exchange_code(
            code=code, redirect_uri=redirect_uri, code_verifier=flow.get("cv")
        )
        claims = authentik.userinfo(tokens.access_token)
        session_store.upsert_user(
            AuthUser(
                user_id=claims.sub,
                email=claims.email,
                username=claims.preferred_username,
            )
        )
        resp = RedirectResponse(dashboard_url, status_code=307)
        _set_cookie(
            resp, session_cookie, sign_session(claims.sub, session_secret), session_max_age_s
        )
        resp.delete_cookie(_FLOW_COOKIE, path="/")
        return resp

    @router.post("/logout")
    def logout() -> Response:
        resp = Response(status_code=204)
        resp.delete_cookie(session_cookie, path="/")
        return resp

    @router.get("/me")
    def me(current_user=Depends(get_current_user)) -> dict:
        # Tier is ALWAYS resolved server-side from the DB (B-CMP-3), never a claim.
        return {
            "user_id": current_user.user_id,
            "tier": tier_guard.get_user_tier(current_user.user_id),
        }

    return router
