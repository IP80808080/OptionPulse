"""
P3.6 — APIKeyManager unit tests (SYNC, no fastapi).

These run in the CI `Lint — auth` job: the file name matches the `test_auth*`
run-guard, and `tests/auth/` is a package so `-k auth` collects it. That job has NO
pytest-asyncio, so every test here is synchronous and exercises the pure pg/valkey
logic via in-memory fakes (the fakes understand exactly the SQL the manager issues).
"""
from __future__ import annotations

import hashlib

from services.api.auth.api_keys import APIKeyManager


# ── in-memory psycopg2-style fake (understands only the manager's queries) ────────
class _FakeCursor:
    def __init__(self, pg) -> None:
        self._pg = pg
        self._result = None
        self.rowcount = 0

    def execute(self, sql, params=()):
        s = " ".join(sql.split())
        if s.startswith("INSERT INTO api_keys"):
            key_hash, user_id, tier = params
            self._pg.rows.append(
                {
                    "id": self._pg.next_id,
                    "key_hash": key_hash,
                    "user_id": user_id,
                    "tier": tier,
                    "request_count": 0,
                    "is_active": True,
                }
            )
            self._pg.next_id += 1
            self.rowcount = 1
        elif s.startswith("SELECT id, user_id, tier, is_active FROM api_keys"):
            (key_hash,) = params
            r = next((r for r in self._pg.rows if r["key_hash"] == key_hash), None)
            self._result = (
                (r["id"], r["user_id"], r["tier"], r["is_active"]) if r else None
            )
        elif s.startswith("UPDATE api_keys SET last_used_at"):
            (key_id,) = params
            for r in self._pg.rows:
                if r["id"] == key_id:
                    r["request_count"] += 1
            self.rowcount = 1
        elif s.startswith("SELECT COUNT(*) FROM api_keys"):
            (user_id,) = params
            n = sum(
                1 for r in self._pg.rows if r["user_id"] == user_id and r["is_active"]
            )
            self._result = (n,)
        elif s.startswith("UPDATE api_keys SET is_active = FALSE"):
            key_id, user_id = params
            n = 0
            for r in self._pg.rows:
                if r["id"] == key_id and r["user_id"] == user_id and r["is_active"]:
                    r["is_active"] = False
                    n += 1
            self.rowcount = n
        else:  # pragma: no cover - guards against a query the fake doesn't model
            raise AssertionError(f"unexpected SQL: {s}")

    def fetchone(self):
        return self._result


class _FakePg:
    def __init__(self) -> None:
        self.rows = []
        self.next_id = 1

    def cursor(self):
        return _FakeCursor(self)

    def commit(self):
        pass


class _FakeValkey:
    def __init__(self) -> None:
        self.store = {}

    def incr(self, key):
        self.store[key] = self.store.get(key, 0) + 1
        return self.store[key]

    def expire(self, key, ttl):
        pass


def _mgr():
    return APIKeyManager(_FakePg(), _FakeValkey())


# ── generate / storage ───────────────────────────────────────────────────────────
def test_generate_api_key_stores_hash_not_plaintext():
    mgr = _mgr()
    raw = mgr.generate_api_key("u_paid", "paid")
    assert isinstance(raw, str) and len(raw) > 20
    stored = mgr._pg.rows[0]["key_hash"]
    assert stored != raw  # plaintext never stored
    assert stored == hashlib.sha256(raw.encode()).hexdigest()
    assert len(stored) == 64  # fits api_keys.key_hash VARCHAR(64)


def test_generate_coerces_user_id_to_text():
    mgr = _mgr()
    mgr.generate_api_key(7, "paid")  # int in → TEXT column
    assert mgr._pg.rows[0]["user_id"] == "7"


# ── verify ───────────────────────────────────────────────────────────────────────
def test_verify_api_key_returns_none_for_wrong_key():
    mgr = _mgr()
    mgr.generate_api_key("u_paid", "paid")
    assert mgr.verify_api_key("definitely-not-the-key") is None


def test_verify_api_key_returns_row_and_increments_count():
    mgr = _mgr()
    raw = mgr.generate_api_key("u_paid", "paid")
    row = mgr.verify_api_key(raw)
    assert row["user_id"] == "u_paid"
    assert row["tier"] == "paid"
    assert mgr._pg.rows[0]["request_count"] == 1
    mgr.verify_api_key(raw)
    assert mgr._pg.rows[0]["request_count"] == 2


def test_verify_revoked_key_returns_none():
    mgr = _mgr()
    raw = mgr.generate_api_key("u_paid", "paid")
    key_id = mgr._pg.rows[0]["id"]
    assert mgr.revoke_api_key(key_id, "u_paid") is True
    assert mgr.verify_api_key(raw) is None


# ── rate limiting ────────────────────────────────────────────────────────────────
def test_rate_limit_paid_blocks_at_61():
    mgr = _mgr()
    assert all(mgr.check_rate_limit("u_paid", "paid") for _ in range(60))
    assert mgr.check_rate_limit("u_paid", "paid") is False  # 61st


def test_rate_limit_trial_blocks_at_11():
    mgr = _mgr()
    assert all(mgr.check_rate_limit("u_t", "trial") for _ in range(10))
    assert mgr.check_rate_limit("u_t", "trial") is False  # 11th


def test_rate_limit_founder_unlimited():
    mgr = _mgr()
    assert all(mgr.check_rate_limit("u_f", "founder") for _ in range(1000))
    assert mgr._valkey.store == {}  # founder never touches the counter


def test_rate_limit_unknown_tier_fails_closed_to_trial_limit():
    mgr = _mgr()
    # trial_expired (or any unknown tier) must NOT be treated as unlimited
    assert all(mgr.check_rate_limit("u_x", "trial_expired") for _ in range(10))
    assert mgr.check_rate_limit("u_x", "trial_expired") is False


# ── revoke / counting ────────────────────────────────────────────────────────────
def test_revoke_other_users_key_returns_false():
    mgr = _mgr()
    mgr.generate_api_key("owner", "paid")
    key_id = mgr._pg.rows[0]["id"]
    assert mgr.revoke_api_key(key_id, "someone_else") is False
    assert mgr._pg.rows[0]["is_active"] is True  # untouched


def test_revoke_twice_is_idempotent_false():
    mgr = _mgr()
    mgr.generate_api_key("owner", "paid")
    key_id = mgr._pg.rows[0]["id"]
    assert mgr.revoke_api_key(key_id, "owner") is True
    assert mgr.revoke_api_key(key_id, "owner") is False


def test_active_key_count_tracks_generate_and_revoke():
    mgr = _mgr()
    for _ in range(3):
        mgr.generate_api_key("u_paid", "paid")
    assert mgr.active_key_count("u_paid") == 3
    mgr.revoke_api_key(mgr._pg.rows[0]["id"], "u_paid")
    assert mgr.active_key_count("u_paid") == 2
