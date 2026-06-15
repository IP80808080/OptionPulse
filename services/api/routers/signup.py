"""
Trial signup router — POST /api/v1/signup/trial (TRIAL.1).

Public, unauthenticated endpoint that starts a 7-day free trial. It creates the
user at ``tier='trial'`` (B-CMP-3 — never paid; the tier is set explicitly in the
INSERT and CHECK-constrained at the DB layer) and kicks off the onboarding email
sequence. A duplicate email returns 400 rather than creating a second user.

``fastapi`` is imported at module top but absent from the CI images, so the router
test is guarded by ``pytest.importorskip("fastapi")``. A factory takes the injected
``TrialOnboarding`` so the backend is testable with FastAPI's TestClient. Pydantic
``str`` (not ``EmailStr``) avoids the optional email-validator dependency.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field


class TrialSignupRequest(BaseModel):
    email: str = Field(max_length=254)
    name: str = Field(max_length=100)


def create_signup_router(trial_onboarding) -> APIRouter:
    router = APIRouter(prefix="/api/v1/signup", tags=["signup"])

    @router.post("/trial")
    async def trial_signup(body: TrialSignupRequest):
        try:
            result = trial_onboarding.onboard_new_user(body.email, body.name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {"message": "Trial started", "expires": result["trial_expires"].isoformat()}

    return router
