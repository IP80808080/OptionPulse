"""
PAID.2 — custom filter builder router tests (fastapi).

``fastapi`` is absent from the CI images, so this whole module is skipped there via
the module-level ``pytest.importorskip`` (it runs locally / in a venv with FastAPI
installed). It is still collected by the ``-k`` jobs because ``tests/api/`` is a
package — the importorskip turns it into a clean skip rather than a collection error,
exactly like ``tests/auth/test_api_keys_router.py``.

Covers the six PAID.2 acceptance criteria: 6th filter → 400 (max 5 active); invalid
instrument → 400; founder-only signal type → 400 for a paid user; DELETE of another
user's filter → 404; GET returns only active filters; GET → 403 for a trial user.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from services.api.auth.tier_guard import TierGuard  # noqa: E402
from services.api.routers.filters import create_filters_router  # noqa: E402


# ── tier-guard backing DB (mirrors the P3.6 router-test fakes) ──────────────────────
class _TierCursor:
    def __init__(self, tier) -> None:
        self._tier = tier
        self._r = None

    def execute(self, sql, params=None):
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


# ── user_filters backing DB (the router's pg) ───────────────────────────────────────
class _FiltersCursor:
    def __init__(self, db) -> None:
        self._db = db
        self._one = None
        self.rowcount = 0

    def execute(self, sql, params=None):
        s = " ".join(sql.split())
        if s.startswith("SELECT COUNT(*)"):
            self._one = (self._db.active_count,)
        elif s.startswith("INSERT INTO user_filters"):
            self._db.inserted.append(params)
            self._one = (self._db.new_id,)
        elif s.startswith("SELECT id, filter_name"):
            pass  # rows served via fetchall
        elif s.startswith("UPDATE user_filters SET is_active"):  # soft delete
            self._db.deleted.append(params)
            self.rowcount = self._db.delete_rowcount
        elif s.startswith("UPDATE user_filters"):  # FE3.1 edit
            self._db.updated.append(params)
            self.rowcount = self._db.update_rowcount

    def fetchone(self):
        return self._one

    def fetchall(self):
        return self._db.rows


class _FiltersDb:
    def __init__(
        self, active_count=0, new_id=1, rows=None, delete_rowcount=1, update_rowcount=1
    ) -> None:
        self.active_count = active_count
        self.new_id = new_id
        self.rows = rows or []
        self.delete_rowcount = delete_rowcount
        self.update_rowcount = update_rowcount
        self.inserted = []
        self.deleted = []
        self.updated = []

    def cursor(self):
        return _FiltersCursor(self)

    def commit(self):
        pass


def _build(pg_db, tier="paid", user_id="u_paid"):
    guard = TierGuard(_TierDb(tier))
    get_user = lambda: SimpleNamespace(user_id=user_id, tier=tier)  # noqa: E731
    app = FastAPI()
    app.include_router(create_filters_router(pg_db, guard, get_user))
    return TestClient(app)


_VALID = {
    "filter_name": "My NIFTY OI watch",
    "instruments": ["RELIANCE", "NIFTY"],
    "signal_types": ["OI_SPIKE"],
    "min_confidence": 70,
}


# ── create ──────────────────────────────────────────────────────────────────────────
def test_create_filter_succeeds_for_paid_user():
    db = _FiltersDb(active_count=0, new_id=42)
    resp = _build(db).post("/api/v1/filters", json=_VALID)
    assert resp.status_code == 200
    assert resp.json() == {"filter_id": 42, "created": True}
    # instruments persisted upper-cased; user_id is the TEXT subject
    params = db.inserted[0]
    assert params[0] == "u_paid"
    assert params[2] == ["RELIANCE", "NIFTY"]


def test_create_returns_400_on_sixth_filter():
    db = _FiltersDb(active_count=5)
    resp = _build(db).post("/api/v1/filters", json=_VALID)
    assert resp.status_code == 400
    assert db.inserted == []  # never inserted the 6th


def test_create_rejects_instrument_not_in_universe():
    db = _FiltersDb()
    body = {**_VALID, "instruments": ["INVALIDSTOCK"]}
    resp = _build(db).post("/api/v1/filters", json=body)
    assert resp.status_code == 400
    assert "not in paid universe" in resp.json()["detail"]
    assert db.inserted == []


def test_create_rejects_founder_only_signal_type():
    db = _FiltersDb()
    # GEX_FLIP is a founder-only (Tier-0) signal, not in the paid allowlist
    body = {**_VALID, "signal_types": ["GEX_FLIP"]}
    resp = _build(db).post("/api/v1/filters", json=body)
    assert resp.status_code == 400
    assert "not available in paid tier" in resp.json()["detail"]
    assert db.inserted == []


def test_create_forbidden_for_trial_user():
    resp = _build(_FiltersDb(), tier="trial").post("/api/v1/filters", json=_VALID)
    assert resp.status_code == 403


# ── list ──────────────────────────────────────────────────────────────────────────
def test_list_returns_only_active_filters():
    rows = [
        (1, "f1", ["NIFTY"], ["OI_SPIKE"], 60, None, False),
        (2, "f2", ["RELIANCE"], ["PCR_EXTREME"], 75, 5000000, False),
    ]
    resp = _build(_FiltersDb(rows=rows)).get("/api/v1/filters")
    assert resp.status_code == 200
    out = resp.json()["filters"]
    assert [f["id"] for f in out] == [1, 2]
    assert out[0]["filter_name"] == "f1"


def test_list_forbidden_for_trial_user():
    resp = _build(_FiltersDb(), tier="trial").get("/api/v1/filters")
    assert resp.status_code == 403


# ── delete ──────────────────────────────────────────────────────────────────────────
def test_delete_own_filter_succeeds():
    db = _FiltersDb(delete_rowcount=1)
    resp = _build(db).delete("/api/v1/filters/7")
    assert resp.status_code == 200
    assert resp.json() == {"deleted": True}
    # soft + owner-scoped: params carry (filter_id, user_id)
    assert db.deleted[0] == (7, "u_paid")


def test_delete_other_users_filter_returns_404():
    db = _FiltersDb(delete_rowcount=0)  # owner-scoped WHERE matched nothing
    resp = _build(db).delete("/api/v1/filters/7")
    assert resp.status_code == 404


# ── edit (PUT, FE3.1 / ADR-0027) ────────────────────────────────────────────────────
def test_update_own_filter_succeeds():
    db = _FiltersDb(update_rowcount=1)
    resp = _build(db).put("/api/v1/filters/7", json=_VALID)
    assert resp.status_code == 200
    assert resp.json() == {"filter_id": 7, "updated": True}
    # owner-scoped + upper-cased instruments; params end with (filter_id, user_id)
    params = db.updated[0]
    assert params[1] == ["RELIANCE", "NIFTY"]  # instruments upper-cased
    assert params[-2:] == (7, "u_paid")  # WHERE id = %s AND user_id = %s
    assert db.deleted == []  # an edit must not soft-delete


def test_update_other_users_filter_returns_404():
    db = _FiltersDb(update_rowcount=0)  # owner-scoped WHERE matched nothing
    resp = _build(db).put("/api/v1/filters/7", json=_VALID)
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


def test_update_rejects_instrument_not_in_universe():
    db = _FiltersDb()
    body = {**_VALID, "instruments": ["INVALIDSTOCK"]}
    resp = _build(db).put("/api/v1/filters/7", json=body)
    assert resp.status_code == 400
    assert "not in paid universe" in resp.json()["detail"]
    assert db.updated == []  # rejected before the UPDATE


def test_update_rejects_founder_only_signal_type():
    db = _FiltersDb()
    # GEX_FLIP is a founder-only (Tier-0) signal — an edit cannot smuggle it in
    body = {**_VALID, "signal_types": ["GEX_FLIP"]}
    resp = _build(db).put("/api/v1/filters/7", json=body)
    assert resp.status_code == 400
    assert "not available in paid tier" in resp.json()["detail"]
    assert db.updated == []


def test_update_forbidden_for_trial_user():
    resp = _build(_FiltersDb(), tier="trial").put("/api/v1/filters/7", json=_VALID)
    assert resp.status_code == 403


# ── router mounts all four methods (AC4 — reachable, not 404-not-found) ──────────────
def test_router_exposes_get_post_put_delete():
    router = create_filters_router(_FiltersDb(), TierGuard(_TierDb()), lambda: None)
    by_path: dict[str, set] = {}
    for r in router.routes:
        by_path.setdefault(r.path, set()).update(r.methods or set())
    assert {"GET", "POST"} <= by_path["/api/v1/filters"]
    assert {"PUT", "DELETE"} <= by_path["/api/v1/filters/{filter_id}"]
