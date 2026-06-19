"""Cache-strategy hardening (G7) — stampede guard + bounded-TTL helpers — stub.

Core caching ALREADY EXISTS on Valkey/Redis (live:vix, dedup, SSE; see
`services/api/readers.py` `_vget`/`_vfloat`). This module does NOT add new caching
infrastructure — it HARDENS the existing Valkey cache with:
  • a stampede (thundering-herd) guard so a hot-key miss does not trigger N
    concurrent recomputes, and
  • bounded-TTL helpers so every cached entry carries an explicit, capped expiry.

G7 boundaries (load-bearing):
  • Reuses the EXISTING Valkey client — NO new cache infra (G7 criterion 3).
  • Hardening MUST NOT change signal semantics — cached VALUES are byte-identical
    to today; only freshness/recompute coordination changes (G7 criterion 2).
  • MUST NOT regress B-CMP-3 tier gating — caching sits below the access layer and
    never broadens who can read what (G7 criterion 4).

# TODO: implement
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

# Hard upper bound on any cache TTL (seconds). No caller may exceed this — every
# entry is guaranteed to expire, so stale data cannot persist indefinitely.
MAX_TTL_SECONDS = 300


def bounded_ttl(requested_seconds: int) -> int:
    """Clamp a requested TTL to (0, MAX_TTL_SECONDS]. Guarantees a bounded expiry.

    A TTL <= 0 or > MAX_TTL_SECONDS is coerced into the valid range so no entry is
    written without an explicit, capped expiry (G7 criterion 2).
    """
    # TODO: implement — clamp into (0, MAX_TTL_SECONDS].
    raise NotImplementedError


def get_or_recompute(valkey_client, key: str, recompute, ttl_seconds: int):
    """Stampede-guarded read-through against the EXISTING Valkey client.

    On hit: return the cached value. On miss: acquire a short-lived per-key lock so
    only ONE caller runs `recompute()`; concurrent callers wait for/read the freshly
    populated value instead of all recomputing (stampede protection, G7 criterion 2).

    The cached value is byte-identical to the un-hardened path — semantics unchanged.
    `valkey_client` is the existing client; this function creates NO new infra.
    """
    # TODO: implement — read-through with per-key lock + bounded_ttl() on write.
    raise NotImplementedError
