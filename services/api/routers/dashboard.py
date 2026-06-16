"""
Dashboard read endpoints (FE1.2) — tier-gated indicator panels over derived state.

`GET /api/v1/dashboard/{vix,pcr,gex,max-pain,oi,option-chain}` each resolve the
caller (session or API key via `get_current_user` — anon → 401) and return either the
numeric panel (founder/paid) or a `locked` teaser carrying only a category + symbol
label (trial/trial_expired). The numeric is computed ONLY for an entitled tier
(`gate_panel`), so a locked response structurally cannot leak a restricted value
(B-CMP-3). Panels with no backing derived state return a `coming_soon` shell — never a
fabricated number (B-AI-3).

`fastapi` is imported at module top (absent from the auth/billing CI images) so the
route test is `pytest.importorskip`-guarded; the gating/serialization logic itself is
pure (`services.api.readers`) and unit-tested dependency-free in CI. A factory injects
the guard, the `get_current_user` dependency, and the Valkey / ClickHouse clients so
the router is testable with FastAPI's TestClient and the backends are injectable.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from services.api import readers
from services.api.auth.tier_guard import TierGuard


def create_dashboard_router(
    tier_guard: TierGuard,
    get_current_user,
    *,
    valkey=None,
    ch_client=None,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])

    @router.get("/vix")
    async def vix(current_user=Depends(get_current_user)):
        return readers.gate_panel(
            tier_guard,
            current_user.user_id,
            panel="vix",
            symbol="INDIA_VIX",
            build_value=lambda: readers.read_vix(valkey),
        )

    @router.get("/pcr/{symbol}")
    async def pcr(symbol: str, current_user=Depends(get_current_user)):
        return readers.gate_panel(
            tier_guard,
            current_user.user_id,
            panel="pcr",
            symbol=symbol,
            build_value=lambda: readers.read_pcr(valkey, ch_client, symbol),
        )

    @router.get("/gex/{symbol}")
    async def gex(symbol: str, current_user=Depends(get_current_user)):
        return readers.gate_panel(
            tier_guard,
            current_user.user_id,
            panel="gex",
            symbol=symbol,
            build_value=lambda: readers.read_gex(valkey, symbol),
        )

    @router.get("/max-pain/{symbol}")
    async def max_pain(symbol: str, current_user=Depends(get_current_user)):
        return readers.gate_panel(
            tier_guard,
            current_user.user_id,
            panel="max_pain",
            symbol=symbol,
            build_value=lambda: readers.read_max_pain(ch_client, symbol),
        )

    @router.get("/oi/{symbol}")
    async def oi(symbol: str, current_user=Depends(get_current_user)):
        return readers.gate_panel(
            tier_guard,
            current_user.user_id,
            panel="oi",
            symbol=symbol,
            build_value=lambda: readers.read_oi_heatmap(ch_client, symbol),
        )

    @router.get("/option-chain/{symbol}")
    async def option_chain(symbol: str, current_user=Depends(get_current_user)):
        return readers.gate_panel(
            tier_guard,
            current_user.user_id,
            panel="option_chain",
            symbol=symbol,
            build_value=lambda: readers.read_option_chain(ch_client, symbol),
        )

    return router
