"""
Thin async client for the Listmonk REST API.

Listmonk docs: https://listmonk.app/docs/apis/apis/
Authentication: HTTP Basic auth (LISTMONK_ADMIN_USER / LISTMONK_ADMIN_PASSWORD).

Only the methods required by the newsletter service are implemented here.
The base URL is read from LISTMONK_BASE_URL (default: http://listmonk:9000
so it resolves correctly inside the Docker network).
"""

from __future__ import annotations

import logging
import os

import aiohttp

log = logging.getLogger(__name__)

_DEFAULT_BASE_URL = "http://listmonk:9000"


class ListmonkClient:
    def __init__(self) -> None:
        self._base = os.getenv("LISTMONK_BASE_URL", _DEFAULT_BASE_URL).rstrip("/")
        self._user = os.getenv("LISTMONK_ADMIN_USER", "optionpulse")
        self._password = os.getenv("LISTMONK_ADMIN_PASSWORD", "")
        self._auth = aiohttp.BasicAuth(self._user, self._password)

    # ── Subscribers ───────────────────────────────────────────────────────────

    async def add_subscriber(
        self,
        email: str,
        name: str,
        list_ids: list[int],
        *,
        status: str = "enabled",
    ) -> dict:
        """
        Add or update a subscriber.  Returns the Listmonk subscriber object.
        Uses the preconfirm_subscriptions flag so no opt-in email fires for
        programmatic imports — use only when the subscriber already confirmed
        via another channel (e.g. the web sign-up form).
        """
        payload = {
            "email": email,
            "name": name,
            "status": status,
            "lists": list_ids,
            "preconfirm_subscriptions": True,
        }
        async with aiohttp.ClientSession(auth=self._auth) as session:
            async with session.post(f"{self._base}/api/subscribers", json=payload) as resp:
                resp.raise_for_status()
                data = await resp.json()
                log.info("listmonk: subscriber added id=%s email=%s", data["data"]["id"], email)
                return data["data"]

    # ── Campaigns ─────────────────────────────────────────────────────────────

    async def create_campaign(
        self,
        name: str,
        subject: str,
        html_body: str,
        text_body: str,
        list_ids: list[int],
    ) -> int:
        """Create a campaign (draft). Returns the campaign ID."""
        payload = {
            "name": name,
            "subject": subject,
            "lists": list_ids,
            "type": "regular",
            "content_type": "html",
            "body": html_body,
            "altbody": text_body,
        }
        async with aiohttp.ClientSession(auth=self._auth) as session:
            async with session.post(f"{self._base}/api/campaigns", json=payload) as resp:
                resp.raise_for_status()
                data = await resp.json()
                campaign_id: int = data["data"]["id"]
                log.info("listmonk: campaign created id=%d name=%r", campaign_id, name)
                return campaign_id

    async def start_campaign(self, campaign_id: int) -> None:
        """Transition a draft campaign to 'running' (begins delivery)."""
        payload = {"status": "running"}
        async with aiohttp.ClientSession(auth=self._auth) as session:
            url = f"{self._base}/api/campaigns/{campaign_id}/status"
            async with session.put(url, json=payload) as resp:
                resp.raise_for_status()
                log.info("listmonk: campaign %d started", campaign_id)

    async def create_and_send(
        self,
        name: str,
        subject: str,
        html_body: str,
        text_body: str,
        list_ids: list[int],
    ) -> int:
        """Create and immediately start a campaign. Returns the campaign ID."""
        campaign_id = await self.create_campaign(name, subject, html_body, text_body, list_ids)
        await self.start_campaign(campaign_id)
        return campaign_id

    # ── Lists ─────────────────────────────────────────────────────────────────

    async def get_lists(self) -> list[dict]:
        """Return all mailing lists."""
        async with aiohttp.ClientSession(auth=self._auth) as session:
            async with session.get(f"{self._base}/api/lists") as resp:
                resp.raise_for_status()
                data = await resp.json()
                return data["data"]["results"]
