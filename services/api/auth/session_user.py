"""
Session token signing + the concrete `get_session_user` dependency (FE1.1).

The dashboard uses a Backend-for-Frontend (BFF) session: after the Authentik OIDC
code exchange the server sets a SIGNED, opaque session cookie carrying only the user's
Authentik subject (`sub`). No access/ID token ever reaches the browser (B-SEC-1) — the
cookie is an HMAC-SHA256-signed value the server verifies on every request without a
DB round-trip or token replay.

`sign_blob`/`verify_blob`/`sign_session`/`verify_session`/`SessionUser` are pure stdlib
(no fastapi/web dependency) so they unit-test in the auth CI image (which has no
fastapi). `make_get_session_user` lazy-imports `fastapi.Request` INSIDE the factory
(mirrors `TierGuard.require_tier`) so importing this module stays clean where fastapi
is absent.

The session secret comes from `SESSION_SECRET` (env / secret manager, B-SEC-1) — never
hardcoded. `get_session_user` is a SOFT resolver: it returns the `SessionUser` or
`None` (never raises), so `make_get_current_user` can fall back to the API key.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

_SCHEME = "v1"


@dataclass(frozen=True)
class SessionUser:
    """Authenticated browser principal — same attribute shape (`.user_id`) that
    `TierGuard.require_tier` and the routers expect from the API-key identity."""

    user_id: str
    email: str = ""
    username: str = ""


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + ("=" * (-len(s) % 4)))


def _sig(body: str, secret: str) -> str:
    mac = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256)
    return _b64e(mac.digest())


def sign_blob(obj: dict, secret: str, *, issued_at: int | None = None) -> str:
    """Return an HMAC-signed `v1.<payload>.<sig>` token carrying `obj` + an `iat`."""
    if not secret:
        raise ValueError("a signing secret is required (B-SEC-1)")
    body_obj = dict(obj)
    body_obj["iat"] = int(time.time()) if issued_at is None else int(issued_at)
    payload = _b64e(
        json.dumps(body_obj, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    body = f"{_SCHEME}.{payload}"
    return f"{body}.{_sig(body, secret)}"


def verify_blob(
    token: str | None,
    secret: str,
    *,
    max_age_s: int | None = None,
    now: int | None = None,
) -> dict | None:
    """Return the decoded payload for a valid, unexpired token, else None (no raise)."""
    if not token or not secret:
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    scheme, payload, sig = parts
    if scheme != _SCHEME:
        return None
    body = f"{scheme}.{payload}"
    if not hmac.compare_digest(sig, _sig(body, secret)):
        return None
    try:
        data = json.loads(_b64d(payload))
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    if max_age_s is not None:
        current = int(time.time()) if now is None else int(now)
        if current - int(data.get("iat", 0)) > max_age_s:
            return None
    return data


def sign_session(user_id: str, secret: str, *, issued_at: int | None = None) -> str:
    """Sign an opaque session cookie carrying the Authentik subject."""
    return sign_blob({"sub": user_id}, secret, issued_at=issued_at)


def verify_session(
    token: str | None,
    secret: str,
    *,
    max_age_s: int | None = None,
    now: int | None = None,
) -> str | None:
    """Return the `user_id` (`sub`) for a valid session token, else None."""
    data = verify_blob(token, secret, max_age_s=max_age_s, now=now)
    if not data:
        return None
    return data.get("sub") or None


def make_get_session_user(
    secret: str, *, cookie_name: str = "op_session", max_age_s: int | None = None
):
    """Build the FastAPI session-resolver dependency. SOFT — returns SessionUser|None,
    never raises, so the combined dependency can fall back to the API key.

    Binds the session cookie via `Cookie(alias=...)` (not the `Request` object): the
    `Cookie(...)` default is a runtime value FastAPI inspects directly, so it works
    even though `from __future__ import annotations` stringizes the type hint."""
    from fastapi import Cookie  # lazy: fastapi is absent from the auth CI image

    def get_session_user(
        session_cookie: str | None = Cookie(default=None, alias=cookie_name),
    ) -> SessionUser | None:
        user_id = verify_session(session_cookie, secret, max_age_s=max_age_s)
        return None if user_id is None else SessionUser(user_id=user_id)

    return get_session_user
