"""
Custom filter builder router — CRUD for paid-subscriber alert filters (PAID.2 + FE3.1).

POST / GET / PUT / DELETE ``/api/v1/filters``, all gated at ``TierGuard.require_tier("paid")``
(B-CMP-3 — custom filters are a paid capability; a trial/expired principal gets 403).
A paid user may hold at most 5 active filters. On create AND edit, instruments are
validated against the paid-tier universe (``config/paid_tier_universe.yml``, single-sourced
via the PAID.1 loader) and signal types against the paid ``ALLOWED_SIGNAL_TYPES`` allowlist
(imported from the paid emailer, not duplicated) — a founder-only signal type is rejected
so paid users can only filter on signals they are entitled to receive. The same validators
back ``_validate_and_normalize_instruments`` so an EDIT cannot smuggle in an out-of-universe
instrument or a founder-only signal (FE3.1 / ADR-0027).

``PUT /{id}`` (FE3.1 edit) is owner-scoped exactly like DELETE — ``WHERE id AND user_id``,
the ``user_id`` taken from the verified session, never client-supplied — so a user can only
edit their OWN filter (404 otherwise); IDOR is closed at the backend, not the UI (B-CMP-3).

``fastapi`` is imported at module top but is absent from the CI images, so the router
test is guarded by ``pytest.importorskip("fastapi")``. A factory takes the Postgres
connection, the ``TierGuard`` and the ``get_current_user`` dependency so the backends
are injectable and the router is TestClient-testable. Postgres access is psycopg2-style
(``%s``); ``user_id`` is TEXT (the Authentik subject — the spec's ``current_user.id``
is corrected to ``current_user.user_id``); deletes are soft (``is_active=FALSE``) and
owner-scoped (``WHERE id AND user_id``) so a user can never delete another's filter.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from services.delivery.email.paid_alert_emailer import ALLOWED_SIGNAL_TYPES
from services.delivery.paid.pipeline import _UNIVERSE_PATH, _load_universe

MAX_ACTIVE_FILTERS = 5
MAX_INSTRUMENTS = 50
MAX_SIGNAL_TYPES = 25

#: Paid-tier instrument universe — single-sourced from the PAID.1 config loader.
PAID_TIER_UNIVERSE = _load_universe(_UNIVERSE_PATH)


class FilterCreateRequest(BaseModel):
    filter_name: str = Field(max_length=100)
    instruments: list[str] = Field(default_factory=list)
    signal_types: list[str] = Field(default_factory=list)
    min_confidence: int = Field(default=60, ge=60, le=100)  # paid floor is 60
    min_notional_inr: Optional[int] = Field(default=None, ge=0)
    is_index_only: bool = False


def _validate_and_normalize_instruments(body: FilterCreateRequest) -> list[str]:
    """Shared create+edit validation (FE3.1): count caps, paid-universe instruments,
    paid ``ALLOWED_SIGNAL_TYPES``. Returns the upper-cased instruments or raises 400.
    Reused by both create and PUT so an edit cannot smuggle in a founder-only signal
    type or an out-of-universe instrument."""
    if len(body.instruments) > MAX_INSTRUMENTS:
        raise HTTPException(status_code=400, detail=f"At most {MAX_INSTRUMENTS} instruments")
    if len(body.signal_types) > MAX_SIGNAL_TYPES:
        raise HTTPException(status_code=400, detail=f"At most {MAX_SIGNAL_TYPES} signal types")
    instruments = [i.upper() for i in body.instruments]
    invalid = sorted(set(instruments) - PAID_TIER_UNIVERSE)
    if invalid:
        raise HTTPException(status_code=400, detail=f"Instruments not in paid universe: {invalid}")
    invalid_signals = sorted(set(body.signal_types) - ALLOWED_SIGNAL_TYPES)
    if invalid_signals:
        raise HTTPException(
            status_code=400,
            detail=f"Signal types not available in paid tier: {invalid_signals}",
        )
    return instruments


def create_filters_router(pg, tier_guard, get_current_user) -> APIRouter:
    router = APIRouter(prefix="/api/v1/filters", tags=["filters"])

    @router.post("")
    async def create_filter(
        body: FilterCreateRequest,
        current_user=Depends(tier_guard.require_tier("paid", get_current_user)),
    ):
        instruments = _validate_and_normalize_instruments(body)

        cur = pg.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM user_filters WHERE user_id = %s AND is_active = TRUE",
            (current_user.user_id,),
        )
        if (cur.fetchone()[0] or 0) >= MAX_ACTIVE_FILTERS:
            raise HTTPException(status_code=400, detail="Maximum 5 active filters per user")

        cur.execute(
            """
            INSERT INTO user_filters
                (user_id, filter_name, instruments, signal_types,
                 min_confidence, min_notional, is_index_only)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                current_user.user_id,
                body.filter_name,
                instruments,
                body.signal_types,
                body.min_confidence,
                body.min_notional_inr,
                body.is_index_only,
            ),
        )
        filter_id = cur.fetchone()[0]
        pg.commit()
        return {"filter_id": filter_id, "created": True}

    @router.get("")
    async def list_filters(
        current_user=Depends(tier_guard.require_tier("paid", get_current_user)),
    ):
        cur = pg.cursor()
        cur.execute(
            """
            SELECT id, filter_name, instruments, signal_types,
                   min_confidence, min_notional, is_index_only
            FROM user_filters
            WHERE user_id = %s AND is_active = TRUE
            ORDER BY id
            """,
            (current_user.user_id,),
        )
        cols = (
            "id", "filter_name", "instruments", "signal_types",
            "min_confidence", "min_notional", "is_index_only",
        )
        return {"filters": [dict(zip(cols, row)) for row in cur.fetchall()]}

    @router.put("/{filter_id}")
    async def update_filter(
        filter_id: int,
        body: FilterCreateRequest,
        current_user=Depends(tier_guard.require_tier("paid", get_current_user)),
    ):
        # Re-run the create() validators (FE3.1 / ADR-0027) — an edit cannot smuggle in
        # an out-of-universe instrument or a founder-only signal type. No active-filter
        # count check: editing an existing row does not add one.
        instruments = _validate_and_normalize_instruments(body)
        cur = pg.cursor()
        cur.execute(
            """
            UPDATE user_filters
            SET filter_name = %s, instruments = %s, signal_types = %s,
                min_confidence = %s, min_notional = %s, is_index_only = %s
            WHERE id = %s AND user_id = %s
            """,
            (
                body.filter_name,
                instruments,
                body.signal_types,
                body.min_confidence,
                body.min_notional_inr,
                body.is_index_only,
                filter_id,
                current_user.user_id,  # owner-scoped: never a client-supplied user_id
            ),
        )
        pg.commit()
        if not cur.rowcount:
            raise HTTPException(status_code=404, detail="Filter not found")
        return {"filter_id": filter_id, "updated": True}

    @router.delete("/{filter_id}")
    async def delete_filter(
        filter_id: int,
        current_user=Depends(tier_guard.require_tier("paid", get_current_user)),
    ):
        cur = pg.cursor()
        cur.execute(
            "UPDATE user_filters SET is_active = FALSE WHERE id = %s AND user_id = %s",
            (filter_id, current_user.user_id),
        )
        pg.commit()
        if not cur.rowcount:
            raise HTTPException(status_code=404, detail="Filter not found")
        return {"deleted": True}

    return router
