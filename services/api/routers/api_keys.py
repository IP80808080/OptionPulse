"""
API-key management router — POST/DELETE /api/v1/keys.

Key creation is gated at `TierGuard.require_tier("paid")` (B-CMP-3 — programmatic
access is a paid capability; trial/expired users get 403). The plaintext key is
returned exactly once at creation and is never retrievable afterward (B-SEC-1).

`fastapi` is imported at module top but is absent from the auth CI image, so the
router test is guarded by `pytest.importorskip("fastapi")`. A factory takes the
`APIKeyManager`, the `TierGuard`, and the `get_current_user` dependency so the router
is testable with FastAPI's TestClient and the backends are injectable.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from services.api.auth.api_keys import APIKeyManager
from services.api.auth.tier_guard import TierGuard

MAX_ACTIVE_KEYS = 3


def create_api_keys_router(
    api_key_manager: APIKeyManager,
    tier_guard: TierGuard,
    get_current_user,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/keys", tags=["api-keys"])

    @router.post("")
    async def create_key(
        current_user=Depends(tier_guard.require_tier("paid", get_current_user)),
    ):
        user_id = current_user.user_id
        if api_key_manager.active_key_count(user_id) >= MAX_ACTIVE_KEYS:
            raise HTTPException(
                status_code=400, detail="Maximum 3 active API keys per user"
            )
        tier = tier_guard.get_user_tier(user_id)
        raw_key = api_key_manager.generate_api_key(user_id, tier)
        return {
            "api_key": raw_key,
            "warning": "Save this key — it cannot be shown again",
        }

    @router.delete("/{key_id}")
    async def revoke_key(key_id: int, current_user=Depends(get_current_user)):
        if not api_key_manager.revoke_api_key(key_id, current_user.user_id):
            raise HTTPException(status_code=404, detail="Key not found")
        return {"revoked": True}

    return router
