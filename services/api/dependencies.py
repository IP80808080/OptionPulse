"""
FastAPI auth dependencies — combine Authentik session auth (browser) with API-key
auth (programmatic), preferring the session when both are present.

`fastapi` is imported at module top but is absent from the auth CI image, so the
tests that exercise these dependencies are guarded by `pytest.importorskip("fastapi")`
(run locally, skipped in CI). The dependencies are built by factories that take the
`APIKeyManager` and a session-resolver, so they are testable with FastAPI's
TestClient and the auth backends are injectable.

Correctness note: the PLAYBOOK pseudocode wired `get_current_user` as
`session_user or api_key_user` with BOTH as eager `Depends`. FastAPI resolves every
`Depends` before the function body runs, so the API-key dependency would 401 on a
plain browser request (no `X-Api-Key` header) before the `or` is ever evaluated.
Here the combiner resolves the session FIRST and only touches the API-key path when
there is no session — which is what "prefer session over API key" actually requires.
"""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException

from services.api.auth.api_keys import ApiKeyIdentity, APIKeyManager


def _resolve_api_key(
    api_key_manager: APIKeyManager, x_api_key: str | None, missing_detail: str
) -> ApiKeyIdentity:
    if not x_api_key:
        raise HTTPException(status_code=401, detail=missing_detail)
    row = api_key_manager.verify_api_key(x_api_key)
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid or revoked API key")
    if not api_key_manager.check_rate_limit(row["user_id"], row["tier"]):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    return ApiKeyIdentity(user_id=row["user_id"], tier=row["tier"])


def make_api_key_dependency(api_key_manager: APIKeyManager):
    """A pure API-key dependency: requires `X-Api-Key`, verifies, rate-limits."""

    def get_user_from_api_key(x_api_key: str = Header(None)) -> ApiKeyIdentity:
        return _resolve_api_key(
            api_key_manager, x_api_key, "X-Api-Key header required"
        )

    return get_user_from_api_key


def make_get_current_user(api_key_manager: APIKeyManager, get_session_user):
    """Combined dependency: prefer the Authentik session (browser); fall back to the
    API key (programmatic). `get_session_user` is itself a dependency that returns the
    session principal or None."""

    def get_current_user(
        x_api_key: str = Header(None),
        session_user=Depends(get_session_user),
    ):
        if session_user is not None:
            return session_user
        return _resolve_api_key(
            api_key_manager,
            x_api_key,
            "Authentication required (session or X-Api-Key)",
        )

    return get_current_user
