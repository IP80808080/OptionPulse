"""
APIKeyManager — programmatic-access keys for paid subscribers (Whale sub-tier)
plus per-tier rate limiting (B-CMP-3) and SHA-256-only storage (B-SEC-1).

Boundary conditions (boundary-guardian, P3.6):
  • B-SEC-1: the plaintext key exists ONLY in the return value of
    `generate_api_key`. It is never logged, never echoed, and never written to a
    column — only its `hashlib.sha256` hex digest (64 chars) lands in
    `api_keys.key_hash`. The manager receives an already-constructed `pg`/`valkey`
    (dependency-injected); it never builds a DSN/credential from a source literal.
  • B-CMP-3: programmatic access is a paid-tier capability — key creation is gated
    upstream at `TierGuard.require_tier("paid")`, and `check_rate_limit` throttles
    per tier (founder unlimited, paid 60/min, trial 10/min). An unknown/expired tier
    falls back to the MOST restrictive limit (fail-closed), never to unlimited.
  • B-CMP-2: `api_keys` is NOT an append-only compliance table (only
    `status_attestations` + `audit_log` are), so UPDATEs to `last_used_at`,
    `request_count`, and `is_active` are legitimate.

Schema note: the real `api_keys` table (db/postgres/migrations/003) keys on
`user_id TEXT REFERENCES users(user_id)` — NOT the spec pseudocode's `int`. The
table already exists, so this step adds NO migration. Postgres access is sync
psycopg2 with `%s` placeholders, consistent with `SessionStore`/`TierGuard`.
"""
from __future__ import annotations

import hashlib
import secrets
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class ApiKeyIdentity:
    """The authenticated principal resolved from an API key (attribute-access,
    consistent with the session user shape that `TierGuard.require_tier` expects)."""

    user_id: str
    tier: str


class APIKeyManager:
    # founder = unlimited (handled by the early return); paid/trial = req/min.
    RATE_LIMITS = {"founder": None, "paid": 60, "trial": 10}
    KEY_BYTES = 32  # 32 bytes → 256 bits of entropy

    def __init__(self, pg, valkey) -> None:
        self._pg = pg
        self._valkey = valkey

    # ── key lifecycle ───────────────────────────────────────────────────────────

    def generate_api_key(self, user_id, tier: str) -> str:
        """Create a key, persist ONLY its SHA-256 hash, return the plaintext once."""
        raw_key = secrets.token_urlsafe(self.KEY_BYTES)
        cur = self._pg.cursor()
        cur.execute(
            "INSERT INTO api_keys (key_hash, user_id, tier) VALUES (%s, %s, %s)",
            (self._hash(raw_key), str(user_id), tier),
        )
        self._pg.commit()
        return raw_key  # plaintext shown once at creation — never stored or logged

    def verify_api_key(self, raw_key: str):
        """Return {'id','user_id','tier'} for a live key, else None (no exception)."""
        cur = self._pg.cursor()
        cur.execute(
            "SELECT id, user_id, tier, is_active FROM api_keys WHERE key_hash = %s",
            (self._hash(raw_key),),
        )
        row = cur.fetchone()
        if row is None or not row[3]:
            return None
        key_id, user_id, tier = row[0], row[1], row[2]
        cur.execute(
            "UPDATE api_keys SET last_used_at = NOW(), request_count = request_count + 1 "
            "WHERE id = %s",
            (key_id,),
        )
        self._pg.commit()
        return {"id": key_id, "user_id": user_id, "tier": tier}

    def revoke_api_key(self, key_id: int, user_id) -> bool:
        """Soft-revoke a key. Scoped to the owner — a user cannot revoke another's
        key (rowcount 0 → False → 404 at the route)."""
        cur = self._pg.cursor()
        cur.execute(
            "UPDATE api_keys SET is_active = FALSE "
            "WHERE id = %s AND user_id = %s AND is_active = TRUE",
            (key_id, str(user_id)),
        )
        self._pg.commit()
        return cur.rowcount == 1

    def active_key_count(self, user_id) -> int:
        cur = self._pg.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM api_keys WHERE user_id = %s AND is_active = TRUE",
            (str(user_id),),
        )
        return cur.fetchone()[0]

    # ── rate limiting (Valkey per-minute fixed window) ──────────────────────────

    def check_rate_limit(self, user_id, tier: str) -> bool:
        """True if the request is allowed, False if the per-minute quota is spent."""
        if tier == "founder":
            return True  # unlimited
        # unknown/expired tier → most restrictive limit (fail-closed, never unlimited)
        limit = self.RATE_LIMITS.get(tier)
        if limit is None:
            limit = self.RATE_LIMITS["trial"]
        window = int(time.time() // 60)
        key = f"ratelimit:api:{user_id}:{window}"
        count = self._valkey.incr(key)
        if count == 1:
            self._valkey.expire(key, 60)  # TTL set on first request of the window
        return count <= limit

    # ── helpers ─────────────────────────────────────────────────────────────────

    @staticmethod
    def _hash(raw_key: str) -> str:
        return hashlib.sha256(raw_key.encode()).hexdigest()
