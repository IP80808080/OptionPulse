"""
WhatsAppSender — deliver short alert messages via Twilio or Gupshup.

Provider selected by WHATSAPP_PROVIDER env var (twilio|gupshup).
Credentials loaded from /run/secrets/ paths only — never hardcoded (B-SEC-1).
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

log = logging.getLogger(__name__)

_MAX_CHARS = 160


def _read_secret(path: str) -> str:
    return Path(path).read_text().strip()


class WhatsAppSender:
    def __init__(
        self,
        provider: str | None = None,
        account_sid_path: str = "/run/secrets/twilio_account_sid",
        auth_token_path: str = "/run/secrets/twilio_auth_token",
        from_number: str | None = None,
        to_number: str | None = None,
        gupshup_api_key_path: str = "/run/secrets/gupshup_api_key",
    ) -> None:
        self._provider = provider or os.getenv("WHATSAPP_PROVIDER", "twilio")
        self._from = from_number or os.getenv("WHATSAPP_FROM", "")
        self._to = to_number or os.getenv("WHATSAPP_TO", "")
        self._account_sid_path = account_sid_path
        self._auth_token_path = auth_token_path
        self._gupshup_api_key_path = gupshup_api_key_path

    def _twilio_client(self):
        from twilio.rest import Client  # type: ignore[import]
        sid = _read_secret(self._account_sid_path)
        token = _read_secret(self._auth_token_path)
        return Client(sid, token)

    def _gupshup_key(self) -> str:
        return _read_secret(self._gupshup_api_key_path)

    def send(self, message: str) -> bool:
        if len(message) > _MAX_CHARS:
            message = message[: _MAX_CHARS - 3] + "..."
        try:
            if self._provider == "twilio":
                return self._send_twilio(message)
            return self._send_gupshup(message)
        except Exception:
            log.exception("whatsapp send failed provider=%s", self._provider)
            return False

    def _send_twilio(self, message: str) -> bool:
        client = self._twilio_client()
        client.messages.create(
            from_=f"whatsapp:{self._from}",
            to=f"whatsapp:{self._to}",
            body=message,
        )
        log.debug("whatsapp/twilio sent to=%s", self._to)
        return True

    def _send_gupshup(self, message: str) -> bool:
        import requests  # type: ignore[import]
        key = self._gupshup_key()
        resp = requests.post(
            "https://api.gupshup.io/sm/api/v1/msg",
            headers={"apikey": key},
            data={
                "channel": "whatsapp",
                "source": self._from,
                "destination": self._to,
                "message": f'{{"type":"text","text":"{message}"}}',
            },
            timeout=10,
        )
        ok = resp.status_code == 200
        if not ok:
            log.warning("gupshup send failed status=%d", resp.status_code)
        return ok
