"""
Signals API router — tier-gated signal delivery (B-CMP-3).

`/api/v1/signals/live` is gated at `require_tier("paid")` and additionally filters
each returned signal through `TierGuard.can_access_signal` (defence in depth — the
route gate authorizes the *endpoint*, the per-signal gate authorizes each *row*).
`/api/v1/signals/eod` is gated at `require_tier("trial")` and serves only the index
majors (NIFTY/BANKNIFTY), top 3.

`fastapi` is imported at module top but is absent from the auth/billing CI images,
so the router test is guarded by `pytest.importorskip("fastapi")` (runs locally,
skips in CI). A factory takes the guard, the `get_current_user` dependency, and the
two query callables so the router is testable with FastAPI's TestClient and the
ClickHouse access is injectable.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from services.api.auth.tier_guard import TierGuard


def create_signals_router(
    tier_guard: TierGuard,
    get_current_user,
    query_live,
    query_eod,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/signals", tags=["signals"])

    @router.get("/live")
    async def live(
        current_user=Depends(tier_guard.require_tier("paid", get_current_user)),
        limit: int = 20,
    ):
        tier = tier_guard.get_user_tier(current_user.user_id)
        signals = query_live(limit=limit, tier=tier)
        return {
            "signals": [
                s
                for s in signals
                if tier_guard.can_access_signal(current_user.user_id, s)
            ]
        }

    @router.get("/eod")
    async def eod(
        current_user=Depends(tier_guard.require_tier("trial", get_current_user)),
    ):
        signals = query_eod(symbols=["NIFTY", "BANKNIFTY"], top_n=3)
        return {"signals": signals}

    return router
