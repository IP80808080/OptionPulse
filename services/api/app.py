"""
FastAPI application assembly (FE1.1) — the runnable server the dashboard calls.

`create_app` is a generic assembler: it mounts a list of pre-built routers, locks CORS
to an explicit dashboard-origin allowlist (NEVER `*` — fails closed on a wildcard or an
empty list, B-SEC-1), and adds a `/healthz` probe. `build_app` wires the real backends
from the environment (AuthConfig, AuthentikClient, Postgres, SessionStore, TierGuard,
APIKeyManager, the session + combined-auth dependencies, and the Authentik `/auth`
routes). The signal / dashboard / SSE routers are added in FE1.2 once their concrete
readers exist — they need `query_live`/`query_eod`, which do not exist yet.

`fastapi` is imported at module top (absent from the auth/billing CI images) so the
assembly tests are guarded by `pytest.importorskip("fastapi")`. Secrets (Authentik
client secret, DB DSN, `SESSION_SECRET`) come from the environment / secret manager,
never hardcoded (B-SEC-1).
"""
from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


def parse_origins(raw: str | None) -> list[str]:
    """Split a comma-separated `DASHBOARD_ORIGIN` env value into an allowlist."""
    return [o.strip() for o in (raw or "").split(",") if o.strip()]


def create_app(
    routers=None,
    *,
    cors_origins,
    title: str = "OptionPulse API",
    healthz: bool = True,
) -> FastAPI:
    """Assemble a FastAPI app from pre-built routers with a locked CORS allowlist."""
    origins = list(cors_origins or [])
    if not origins or "*" in origins:
        raise ValueError(
            "CORS origins must be an explicit allowlist — never '*' or empty (B-SEC-1)"
        )
    app = FastAPI(title=title)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )
    if healthz:

        @app.get("/healthz", tags=["health"])
        def healthz_route() -> dict:
            return {"status": "ok"}

    for router in routers or []:
        app.include_router(router)
    return app


def build_app() -> FastAPI:
    """Env-wired production app: Authentik SSO routes + health + locked CORS.

    FE1.2 extends this with the signal / dashboard / SSE routers once their concrete
    ClickHouse/Valkey readers exist."""
    import psycopg2  # lazy: not needed for create_app() unit tests

    from services.api.auth.api_keys import APIKeyManager
    from services.api.auth.authentik_client import AuthentikClient
    from services.api.auth.config import AuthConfig
    from services.api.auth.routes import create_auth_router
    from services.api.auth.session import SessionStore
    from services.api.auth.session_user import make_get_session_user
    from services.api.auth.tier_guard import TierGuard
    from services.api.dependencies import make_get_current_user

    cfg = AuthConfig.from_env()
    session_secret = os.environ["SESSION_SECRET"]  # B-SEC-1: required, no default
    redirect_uri = os.environ.get(
        "AUTHENTIK_REDIRECT_URI", "http://localhost:8000/auth/callback"
    )
    cookie_secure = os.environ.get("COOKIE_SECURE", "true").lower() != "false"

    db = psycopg2.connect(cfg.postgres_dsn)
    authentik = AuthentikClient(cfg)
    session_store = SessionStore(db)
    tier_guard = TierGuard(db)
    # The dashboard authenticates via the BFF session path; the API-key fallback
    # (and its Valkey rate-limiter) is wired in FE1.2 alongside the programmatic API.
    api_key_manager = APIKeyManager(db, None)
    get_session_user = make_get_session_user(session_secret)
    get_current_user = make_get_current_user(api_key_manager, get_session_user)
    auth_router = create_auth_router(
        authentik,
        session_store,
        tier_guard,
        get_current_user,
        redirect_uri=redirect_uri,
        session_secret=session_secret,
        cookie_secure=cookie_secure,
    )
    return create_app(
        [auth_router], cors_origins=parse_origins(os.environ.get("DASHBOARD_ORIGIN"))
    )
