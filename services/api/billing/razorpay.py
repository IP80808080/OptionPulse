"""
RazorpayBillingService — Razorpay Subscriptions lifecycle for the Paid tier.

Replaces Stripe (S3.2) with Razorpay for the India product (ADR-0003). Handles
subscription creation and the four webhook lifecycle events, maintains the
`subscriptions` table, drives the user's `tier`, and writes every transition to
the append-only `audit_log` (B-CMP-2) via ComplianceStore.

Compliance:
  • B-SEC-1: Razorpay key/secret/webhook-secret are read from /run/secrets/ only,
    lazily, never hardcoded. A webhook_secret override exists for tests.
  • B-CMP-2: audit trail goes through ComplianceStore.audit() — INSERT only. The
    `subscriptions`/`users` tables are NOT the append-only compliance tables, so
    their UPDATEs are legitimate (only status_attestations/audit_log are frozen).
  • B-CMP-3: a paid Telegram invite is minted only after on_payment_captured flips
    the user to tier='paid'; the channel manager itself re-checks the DB.

The `razorpay` SDK is imported lazily (absent from the billing CI image) and a
client can be injected for tests. The webhook HMAC is verified natively with
hmac/hashlib, so signature verification needs no SDK and runs in CI.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
from pathlib import Path

from .persistence import ComplianceStore

log = logging.getLogger(__name__)

# period/interval map Razorpay plan semantics; amount is in paise (₹499 = 49900).
PLANS: dict[str, dict] = {
    "monthly":   {"amount_paise": 49900,  "period": "monthly", "interval": 1, "total_count": 12},
    "quarterly": {"amount_paise": 129900, "period": "monthly", "interval": 3, "total_count": 4},
    "annual":    {"amount_paise": 479900, "period": "yearly",  "interval": 1, "total_count": 1},
}
GRACE_PERIOD_DAYS = 3


def _read_secret(path: str) -> str:
    return Path(path).read_text().strip()


class InvalidWebhookSignature(Exception):
    """Raised when the Razorpay webhook HMAC signature does not match (→ HTTP 401)."""


class RazorpayBillingService:

    def __init__(
        self,
        pg_conn,
        *,
        telegram_manager=None,
        api_key_path: str = "/run/secrets/razorpay_key",
        api_secret_path: str = "/run/secrets/razorpay_secret",
        webhook_secret_path: str = "/run/secrets/razorpay_webhook_secret",
        webhook_secret: str | None = None,
        client=None,
    ) -> None:
        self._pg = pg_conn
        self._store = ComplianceStore(pg_conn)
        self._telegram = telegram_manager
        self._api_key_path = api_key_path
        self._api_secret_path = api_secret_path
        self._webhook_secret_path = webhook_secret_path
        self._webhook_secret_override = webhook_secret
        self._client = client

    # ── subscription creation ───────────────────────────────────────────────────

    def create_subscription(self, user_id: str, plan_name: str) -> dict:
        """Create a Razorpay subscription, persist it as 'pending', return the pay link."""
        if plan_name not in PLANS:
            raise ValueError(f"unknown plan: {plan_name}")
        plan = PLANS[plan_name]
        client = self._get_client()
        plan_id = self._ensure_plan(client, plan_name)
        sub = client.subscription.create(
            {
                "plan_id": plan_id,
                "total_count": plan["total_count"],
                "quantity": 1,
                "notify_info": {"notify_email": self._user_email(user_id)},
            }
        )
        cur = self._pg.cursor()
        cur.execute(
            """
            INSERT INTO subscriptions
                (user_id, plan, status, razorpay_sub_id, amount_inr, start_date)
            VALUES (%s, %s, 'pending', %s, %s, CURRENT_DATE)
            """,
            (user_id, plan_name, sub["id"], plan["amount_paise"]),
        )
        self._pg.commit()
        self._store.audit(
            "subscription_created",
            user_id=user_id,
            actor="razorpay",
            details={"razorpay_sub_id": sub["id"], "plan": plan_name},
        )
        return {"subscription_id": sub["id"], "payment_link": sub["short_url"]}

    # ── webhook entrypoint ──────────────────────────────────────────────────────

    def verify_signature(self, payload: bytes, signature: str) -> bool:
        """Razorpay X-Razorpay-Signature = HMAC-SHA256(body, webhook_secret)."""
        expected = hmac.new(
            self._webhook_secret().encode(), payload, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature or "")

    async def handle_webhook(self, payload: bytes, signature: str) -> None:
        """Verify the HMAC then route the event. Raises on an invalid signature."""
        if not self.verify_signature(payload, signature):
            log.warning("razorpay webhook rejected: invalid signature")
            raise InvalidWebhookSignature()
        event = json.loads(payload)
        etype = event.get("event", "")
        handler = {
            "payment.captured": self._on_payment_captured,
            "subscription.charged.failed": self._on_charge_failed,
            "subscription.cancelled": self._on_subscription_cancelled,
            "subscription.completed": self._on_subscription_completed,
        }.get(etype)
        if handler is None:
            log.debug("unhandled razorpay event: %s", etype)
            return
        await handler(event)

    # ── lifecycle handlers ──────────────────────────────────────────────────────

    async def _on_payment_captured(self, event: dict) -> None:
        sub_id = event["payload"]["payment"]["entity"]["subscription_id"]
        row = self._subscription_with_user(sub_id)
        if row is None:
            log.warning("payment.captured for unknown subscription %s", sub_id)
            return
        sub_pk, user_id, email = row
        cur = self._pg.cursor()
        cur.execute(
            "UPDATE subscriptions SET status='active', updated_at=NOW() WHERE id=%s",
            (sub_pk,),
        )
        cur.execute("UPDATE users SET tier='paid' WHERE user_id=%s", (user_id,))
        self._pg.commit()
        self._store.audit(
            "subscription_activated",
            user_id=user_id,
            actor="razorpay",
            details={"razorpay_sub_id": sub_id},
        )
        if self._telegram is not None and email:
            await self._telegram.add_subscriber_to_paid_channel(email)

    async def _on_charge_failed(self, event: dict) -> None:
        sub_id = event["payload"]["subscription"]["entity"]["id"]
        row = self._subscription_with_user(sub_id)
        if row is None:
            return
        sub_pk, user_id, _email = row
        cur = self._pg.cursor()
        # only an active subscription enters the grace period — never re-grace a cancelled one.
        cur.execute(
            "UPDATE subscriptions SET status='grace_period', updated_at=NOW() "
            "WHERE id=%s AND status='active'",
            (sub_pk,),
        )
        self._pg.commit()
        self._store.audit(
            "charge_failed",
            user_id=user_id,
            actor="razorpay",
            details={"razorpay_sub_id": sub_id, "grace_period_days": GRACE_PERIOD_DAYS},
        )

    async def _on_subscription_cancelled(self, event: dict) -> None:
        entity = event["payload"]["subscription"]["entity"]
        sub_id = entity["id"]
        row = self._subscription_with_user(sub_id)
        if row is None:
            return
        sub_pk, user_id, _email = row
        cur = self._pg.cursor()
        cur.execute(
            "UPDATE subscriptions SET status='cancelled', cancelled_at=NOW(), "
            "updated_at=NOW() WHERE id=%s",
            (sub_pk,),
        )
        cur.execute("UPDATE users SET tier='trial' WHERE user_id=%s", (user_id,))
        self._pg.commit()
        self._store.audit(
            "subscription_cancelled",
            user_id=user_id,
            actor="razorpay",
            details={"razorpay_sub_id": sub_id},
        )
        # No telegram_user_id column exists; Razorpay subscription `notes` carry it
        # when set at checkout. Remove only when we can resolve the id.
        tg_id = (entity.get("notes") or {}).get("telegram_user_id")
        if self._telegram is not None and tg_id:
            await self._telegram.remove_subscriber_from_paid_channel(int(tg_id))

    async def _on_subscription_completed(self, event: dict) -> None:
        sub_id = event["payload"]["subscription"]["entity"]["id"]
        row = self._subscription_with_user(sub_id)
        if row is None:
            return
        sub_pk, user_id, _email = row
        cur = self._pg.cursor()
        cur.execute(
            "UPDATE subscriptions SET status='completed', updated_at=NOW() WHERE id=%s",
            (sub_pk,),
        )
        self._pg.commit()
        self._store.audit(
            "subscription_completed",
            user_id=user_id,
            actor="razorpay",
            details={"razorpay_sub_id": sub_id},
        )

    # ── status query ────────────────────────────────────────────────────────────

    def subscription_status(self, user_id: str) -> dict:
        cur = self._pg.cursor()
        cur.execute("SELECT tier FROM users WHERE user_id=%s", (user_id,))
        urow = cur.fetchone()
        cur.execute(
            "SELECT status, next_billing_date FROM subscriptions "
            "WHERE user_id=%s ORDER BY created_at DESC LIMIT 1",
            (user_id,),
        )
        srow = cur.fetchone()
        return {
            "tier": urow[0] if urow else "trial",
            "status": srow[0] if srow else None,
            "next_billing": srow[1] if srow else None,
        }

    # ── helpers ─────────────────────────────────────────────────────────────────

    def _get_client(self):
        if self._client is None:
            import razorpay  # type: ignore[import]

            self._client = razorpay.Client(
                auth=(
                    _read_secret(self._api_key_path),
                    _read_secret(self._api_secret_path),
                )
            )
        return self._client

    def _ensure_plan(self, client, plan_name: str) -> str:
        plan = PLANS[plan_name]
        created = client.plan.create(
            {
                "period": plan["period"],
                "interval": plan["interval"],
                "item": {
                    "name": f"OptionPulse {plan_name.title()}",
                    "amount": plan["amount_paise"],
                    "currency": "INR",
                    "description": f"OptionPulse {plan_name} subscription",
                },
            }
        )
        return created["id"]

    def _webhook_secret(self) -> str:
        if self._webhook_secret_override is not None:
            return self._webhook_secret_override
        return _read_secret(self._webhook_secret_path)

    def _user_email(self, user_id: str) -> str | None:
        cur = self._pg.cursor()
        cur.execute("SELECT email FROM users WHERE user_id=%s", (user_id,))
        row = cur.fetchone()
        return row[0] if row else None

    def _subscription_with_user(self, razorpay_sub_id: str):
        cur = self._pg.cursor()
        cur.execute(
            """
            SELECT s.id, s.user_id, u.email
            FROM subscriptions s
            JOIN users u ON u.user_id = s.user_id
            WHERE s.razorpay_sub_id = %s
            LIMIT 1
            """,
            (razorpay_sub_id,),
        )
        return cur.fetchone()
