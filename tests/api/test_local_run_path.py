"""
P5 local founder run path — startup + runnability tests (SCAFFOLD).

Covers the acceptance criteria for PLAYBOOK steps P5.2 + P5.3:
  • build_app() fails CLEAR (RuntimeError naming the var) on missing SESSION_SECRET
    / empty DASHBOARD_ORIGIN — not a bare KeyError/ValueError (P5.2 AC1/AC2).
  • signup + billing routers are mounted in build_app() with per-route tier gating
    intact (P5.2 AC3, B-CMP-3).
  • TierGuard resolves a FOUNDER_USER_IDS-listed id to 'founder' and an unknown id
    to 'trial_expired' / fail-closed (P5.3 AC3/AC4, B-CMP-3).

`fastapi` is absent from the auth CI image, so the build_app() cases are guarded by
pytest.importorskip("fastapi") (run locally, skip in CI) — same pattern as
tests/auth/test_signals_router.py. The pure TierGuard founder case needs no fastapi.

TODO(P5.2/P5.3): implement the bodies once build_app() hardening + the blueprint land.
"""
from __future__ import annotations

import pytest

from services.api.auth.tier_guard import TierGuard  # noqa: E402


# ── P5.3 — founder bootstrap (pure, no fastapi) ──────────────────────────────────
@pytest.mark.skip(reason="P5.3 scaffold — implement when founder bootstrap lands")
def test_founder_user_id_from_env_resolves_to_founder(monkeypatch):
    """FOUNDER_USER_IDS=<sub> → that user resolves to 'founder' (env is the
    authoritative gate, checked before the DB — tier_guard.py:66)."""
    # TODO: monkeypatch.setenv("FOUNDER_USER_IDS", "auth-sub-uuid")
    # TODO: assert TierGuard(<fake-db>).get_user_tier("auth-sub-uuid") == "founder"
    raise NotImplementedError


@pytest.mark.skip(reason="P5.3 scaffold — implement when founder bootstrap lands")
def test_unknown_user_fails_closed(monkeypatch):
    """An id not in FOUNDER_USER_IDS and absent from the DB → 'trial_expired'
    (fail-closed, never an elevated tier — B-CMP-3)."""
    # TODO: assert TierGuard(<fake-db returning None>).get_user_tier("nobody") == "trial_expired"
    raise NotImplementedError


# ── P5.2 — build_app() startup hardening (needs fastapi) ──────────────────────────
@pytest.mark.skip(reason="P5.2 scaffold — implement when build_app() hardening lands")
def test_missing_session_secret_raises_clear_error(monkeypatch):
    """No SESSION_SECRET → a clear RuntimeError naming the var + remediation,
    not a bare KeyError (P5.2 AC1, app.py:104)."""
    pytest.importorskip("fastapi")
    # TODO: monkeypatch.delenv("SESSION_SECRET", raising=False)
    # TODO: with pytest.raises(RuntimeError, match="SESSION_SECRET"): build_app()
    raise NotImplementedError


@pytest.mark.skip(reason="P5.2 scaffold — implement when build_app() hardening lands")
def test_empty_dashboard_origin_raises_clear_error(monkeypatch):
    """Empty / '*' DASHBOARD_ORIGIN → a clear config error (B-SEC-1, app.py:143)."""
    pytest.importorskip("fastapi")
    raise NotImplementedError


# ── P5.2 — routers mounted (needs fastapi) ───────────────────────────────────────
@pytest.mark.skip(reason="P5.2 scaffold — implement when signup/billing are mounted")
def test_signup_and_billing_routers_mounted():
    """/api/v1/signup/trial and /billing/* are reachable after build_app() mounts
    them; per-route tier gating is unchanged (additive mount, B-CMP-3)."""
    pytest.importorskip("fastapi")
    # TODO: app = build_app(); paths = {r.path for r in app.routes}
    # TODO: assert "/api/v1/signup/trial" in paths and any p.startswith("/billing") for p in paths
    raise NotImplementedError
