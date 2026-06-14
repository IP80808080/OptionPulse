"""
Billing API router — Razorpay subscribe + webhook + status endpoints.

`fastapi` is imported at module top; the billing CI image does not install it, so
tests import this module behind `pytest.importorskip("fastapi")`. The handlers are
thin: all lifecycle logic lives in RazorpayBillingService (billing/razorpay.py).

A factory (`create_billing_router`) takes the service and the `get_current_user`
dependency so the router is trivially testable with FastAPI's TestClient and
dependency overrides.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from services.api.billing.razorpay import (
    InvalidWebhookSignature,
    RazorpayBillingService,
)


def create_billing_router(
    service: RazorpayBillingService, get_current_user
) -> APIRouter:
    router = APIRouter(prefix="/billing", tags=["billing"])

    @router.post("/subscribe/{plan_name}")
    async def subscribe(plan_name: str, current_user=Depends(get_current_user)):
        try:
            result = service.create_subscription(current_user.user_id, plan_name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "payment_link": result["payment_link"],
            "subscription_id": result["subscription_id"],
        }

    @router.post("/webhooks/razorpay")
    async def razorpay_webhook(
        request: Request, x_razorpay_signature: str = Header(default="")
    ):
        payload = await request.body()
        try:
            await service.handle_webhook(payload, x_razorpay_signature)
        except InvalidWebhookSignature as exc:
            raise HTTPException(status_code=401, detail="invalid signature") from exc
        return {"status": "ok"}

    @router.get("/subscription/status")
    async def subscription_status(current_user=Depends(get_current_user)):
        return service.subscription_status(current_user.user_id)

    return router
