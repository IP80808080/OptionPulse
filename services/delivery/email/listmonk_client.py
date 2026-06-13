"""
ListmonkClient — thin wrapper over the self-hosted Listmonk REST API.

Covers the transactional (`/api/tx`) and campaign (`/api/campaigns`) endpoints plus
subscriber management used by the three P3.2 delivery modes (founder digest, paid
alerts, trial digest). Admin credentials are read from ``/run/secrets/`` only
(B-SEC-1) — never hardcoded or logged.

DEVIATION FROM SPEC (justified): the PLAYBOOK spec types this as an async
``aiohttp.ClientSession`` client. ``aiohttp`` is not installed in the delivery CI
image (nor locally), whereas ``requests`` is (and is already the codebase's sync
HTTP choice — see ``founder/pushover.py``). Sync HTTP called from an async context is
an established pattern here (``founder/router.py`` calls sync ``whatsapp.send`` /
``pushover.send`` inside ``async route``), so this client is synchronous and the
emailers call it synchronously. A ``requests.Session``-like object can be injected
for tests; otherwise one is built lazily with HTTP Basic auth.
"""

from __future__ import annotations

import logging
from pathlib import Path

import requests  # type: ignore[import]

log = logging.getLogger(__name__)

BASE_URL = "http://listmonk:9000"  # self-hosted Listmonk in docker-compose


def _read_secret(path: str) -> str:
    return Path(path).read_text().strip()


class ListmonkClient:
    def __init__(
        self,
        base_url: str = BASE_URL,
        admin_user_path: str = "/run/secrets/listmonk_user",
        admin_pass_path: str = "/run/secrets/listmonk_pass",
        session=None,
        timeout: int = 10,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._admin_user_path = admin_user_path
        self._admin_pass_path = admin_pass_path
        self._session = session
        self._timeout = timeout

    def _get_session(self):
        """Build (once) a requests.Session with HTTP Basic auth from secrets."""
        if self._session is None:
            sess = requests.Session()
            sess.auth = (
                _read_secret(self._admin_user_path),
                _read_secret(self._admin_pass_path),
            )
            self._session = sess
        return self._session

    def send_transactional(self, subscriber_email: str, template_id: int, data: dict) -> bool:
        """POST /api/tx — send one templated transactional email. Never raises."""
        body = {
            "subscriber_email": subscriber_email,
            "template_id": template_id,
            "data": data,
        }
        try:
            resp = self._get_session().post(
                f"{self._base_url}/api/tx", json=body, timeout=self._timeout
            )
            ok = resp.status_code == 200
            if not ok:
                log.warning("listmonk tx failed status=%d", resp.status_code)
            return ok
        except Exception:
            log.exception("listmonk tx exception email=%s", subscriber_email)
            return False

    def create_campaign(
        self,
        name: str,
        subject: str,
        list_ids: list[int],
        template_id: int,
        body: str,
    ) -> int | None:
        """POST /api/campaigns — create a regular campaign; return its id or None."""
        payload = {
            "name": name,
            "subject": subject,
            "lists": list_ids,
            "template_id": template_id,
            "body": body,
            "type": "regular",
            "content_type": "html",
        }
        try:
            resp = self._get_session().post(
                f"{self._base_url}/api/campaigns", json=payload, timeout=self._timeout
            )
            if resp.status_code not in (200, 201):
                log.warning("listmonk create_campaign failed status=%d", resp.status_code)
                return None
            return resp.json().get("data", {}).get("id")
        except Exception:
            log.exception("listmonk create_campaign exception name=%s", name)
            return None

    def send_campaign(self, campaign_id: int) -> bool:
        """PUT /api/campaigns/{id}/status -> running. Never raises."""
        try:
            resp = self._get_session().put(
                f"{self._base_url}/api/campaigns/{campaign_id}/status",
                json={"status": "running"},
                timeout=self._timeout,
            )
            return resp.status_code == 200
        except Exception:
            log.exception("listmonk send_campaign exception id=%s", campaign_id)
            return False

    def add_subscriber(
        self, email: str, name: str, list_ids: list[int], attribs: dict | None = None
    ) -> int | None:
        """POST /api/subscribers — create/enable a subscriber; return its id or None."""
        payload = {
            "email": email,
            "name": name,
            "lists": list_ids,
            "attribs": attribs or {},
            "status": "enabled",
        }
        try:
            resp = self._get_session().post(
                f"{self._base_url}/api/subscribers", json=payload, timeout=self._timeout
            )
            if resp.status_code not in (200, 201):
                log.warning("listmonk add_subscriber failed status=%d", resp.status_code)
                return None
            return resp.json().get("data", {}).get("id")
        except Exception:
            log.exception("listmonk add_subscriber exception email=%s", email)
            return None

    def remove_from_list(self, subscriber_id: int, list_id: int) -> bool:
        """DELETE /api/subscribers/{id}/lists/{list_id}. Never raises."""
        try:
            resp = self._get_session().delete(
                f"{self._base_url}/api/subscribers/{subscriber_id}/lists/{list_id}",
                timeout=self._timeout,
            )
            return resp.status_code == 200
        except Exception:
            log.exception("listmonk remove_from_list exception sub=%s", subscriber_id)
            return False
