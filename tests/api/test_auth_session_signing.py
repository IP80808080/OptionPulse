"""
FE1.1 — session-token signing unit tests (PURE stdlib, no fastapi).

`session_user`'s signing primitives carry no web dependency, so — unlike the fastapi
router tests — this module imports cleanly in the auth CI image and RUNS there under
`pytest -k auth` (the filename matches the `find tests/ -name test_auth*` run-guard).
It is the CI-covered guarantee that the BFF session cookie cannot be forged, tampered,
or replayed past its TTL (B-SEC-1).
"""
from __future__ import annotations

from services.api.auth.session_user import (
    sign_blob,
    sign_session,
    verify_blob,
    verify_session,
)

_SECRET = "test-secret-key-do-not-use-in-prod"


def test_session_roundtrip_returns_sub():
    token = sign_session("user-abc", _SECRET)
    assert verify_session(token, _SECRET) == "user-abc"


def test_tampered_payload_is_rejected():
    token = sign_session("user-abc", _SECRET)
    scheme, payload, sig = token.split(".")
    forged = f"{scheme}.{payload}x.{sig}"
    assert verify_session(forged, _SECRET) is None


def test_wrong_secret_is_rejected():
    token = sign_session("user-abc", _SECRET)
    assert verify_session(token, "a-different-secret") is None


def test_none_and_malformed_tokens_return_none():
    assert verify_session(None, _SECRET) is None
    assert verify_session("", _SECRET) is None
    assert verify_session("not-a-token", _SECRET) is None
    assert verify_session("only.two", _SECRET) is None


def test_expired_token_is_rejected_by_max_age():
    # issued at t=1000; check at t=3000 with a 600s window → expired.
    token = sign_session("user-abc", _SECRET, issued_at=1000)
    assert verify_session(token, _SECRET, max_age_s=600, now=3000) is None
    # within the window → still valid.
    assert verify_session(token, _SECRET, max_age_s=600, now=1300) == "user-abc"


def test_blob_roundtrip_preserves_fields():
    token = sign_blob({"state": "s1", "cv": "verifier-xyz"}, _SECRET)
    data = verify_blob(token, _SECRET)
    assert data is not None
    assert data["state"] == "s1"
    assert data["cv"] == "verifier-xyz"
    assert "iat" in data


def test_empty_secret_raises_on_sign():
    try:
        sign_session("user-abc", "")
    except ValueError:
        return
    raise AssertionError("signing with an empty secret must raise (B-SEC-1)")
