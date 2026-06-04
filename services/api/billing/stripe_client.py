"""
StripeClient — Stripe checkout session creation and webhook handling.

stripe is imported lazily so this module loads cleanly in test environments
where the stripe package is not installed.
"""
from __future__ import annotations

import logging

from .config import BillingConfig
from .models import CheckoutResult, StatusAttestation, SubscriberStatus, Tier

log = logging.getLogger(__name__)

_SUBSCRIPTION_ACTIVE = frozenset(("active", "trialing"))
_SUBSCRIPTION_ENDED = frozenset(
    ("canceled", "unpaid", "paused", "incomplete_expired")
)


class StripeClient:

    def __init__(self, cfg: BillingConfig) -> None:
        self._cfg = cfg

    # ── public ────────────────────────────────────────────────────────────────

    def create_checkout_session(
        self,
        user_id: str,
        tier: Tier,
        success_url: str,
        cancel_url: str,
    ) -> CheckoutResult:
        s = self._stripe()
        price_id = (
            self._cfg.stripe_whale_price_id
            if tier == Tier.WHALE
            else self._cfg.stripe_retail_price_id
        )
        session = s.checkout.Session.create(
            mode="subscription",
            line_items=[{"price": price_id, "quantity": 1}],
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={"user_id": user_id, "tier": tier.value},
            subscription_data={"metadata": {"user_id": user_id, "tier": tier.value}},
        )
        log.info(
            "checkout session created  user=%s  tier=%s  session=%s",
            user_id,
            tier.value,
            session.id,
        )
        return CheckoutResult(
            checkout_url=session.url,
            session_id=session.id,
            tier=tier,
        )

    def handle_webhook(
        self, payload: bytes, sig_header: str
    ) -> StatusAttestation | None:
        """
        Verify signature and process a Stripe webhook event.

        Returns a StatusAttestation to persist, or None for events we ignore.
        """
        s = self._stripe()
        try:
            event = s.Webhook.construct_event(
                payload, sig_header, self._cfg.stripe_webhook_secret
            )
        except Exception as exc:
            log.warning("webhook verification failed: %s", exc)
            return None

        etype = event["type"]
        obj = event["data"]["object"]

        if etype in (
            "customer.subscription.created",
            "customer.subscription.updated",
        ):
            return self._subscription_to_attestation(obj)

        if etype in (
            "customer.subscription.deleted",
            "customer.subscription.paused",
        ):
            user_id = obj.get("metadata", {}).get("user_id", "")
            log.info("subscription ended  user=%s  event=%s", user_id, etype)
            return StatusAttestation(
                user_id=user_id,
                status=SubscriberStatus.FREE,
                source="stripe_webhook",
                stripe_customer_id=obj.get("customer", ""),
                metadata={
                    "stripe_event": etype,
                    "subscription_id": obj.get("id"),
                },
            )

        log.debug("unhandled stripe event  type=%s", etype)
        return None

    # ── private ───────────────────────────────────────────────────────────────

    def _stripe(self):
        import stripe

        stripe.api_key = self._cfg.stripe_secret_key
        return stripe

    def _subscription_to_attestation(self, sub: dict) -> StatusAttestation:
        meta = sub.get("metadata", {})
        user_id = meta.get("user_id", "")
        tier_str = meta.get("tier", Tier.RETAIL.value)
        sub_status = sub.get("status", "")

        if sub_status in _SUBSCRIPTION_ACTIVE:
            opra_status = (
                SubscriberStatus.PRO
                if tier_str == Tier.WHALE.value
                else SubscriberStatus.NONPRO
            )
        else:
            opra_status = SubscriberStatus.FREE

        return StatusAttestation(
            user_id=user_id,
            status=opra_status,
            source="stripe_webhook",
            stripe_customer_id=sub.get("customer", ""),
            metadata={
                "stripe_event": "subscription",
                "subscription_id": sub.get("id"),
                "subscription_status": sub_status,
                "tier": tier_str,
            },
        )
