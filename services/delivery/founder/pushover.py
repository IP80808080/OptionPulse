"""
PushoverSender — desktop/mobile push notifications via Pushover API.

URGENT signals get Pushover priority 2 (persistent until acknowledged).
Additionally escalated to priority 2 when VIX > 22 or signal is GEX_FLIP,
regardless of base priority — these are regime-change events.
Credentials loaded from /run/secrets/ only (B-SEC-1).
"""

from __future__ import annotations

import logging
from pathlib import Path

import requests  # type: ignore[import]

log = logging.getLogger(__name__)

API_URL = "https://api.pushover.net/1/messages.json"

SOUND_MAP: dict[str, str] = {
    "URGENT": "siren",
    "HIGH":   "bugle",
    "NORMAL": "none",
    "DIGEST": "none",
}

_PRIORITY_INT: dict[str, int] = {
    "URGENT": 1,
    "HIGH":   0,
    "NORMAL": -1,
    "DIGEST": -2,
}


def _read_secret(path: str) -> str:
    return Path(path).read_text().strip()


class PushoverSender:
    def __init__(
        self,
        app_token_path: str = "/run/secrets/pushover_app_token",
        user_key_path: str = "/run/secrets/pushover_user_key",
    ) -> None:
        self._app_token_path = app_token_path
        self._user_key_path = user_key_path

    def send(
        self,
        title: str,
        message: str,
        priority: str,
        vix: float = 0.0,
        signal_type: str = "",
    ) -> bool:
        app_token = _read_secret(self._app_token_path)
        user_key = _read_secret(self._user_key_path)

        # Escalate to persistent priority=2 for extreme regime events
        _is_regime_event = signal_type in ("GEX_FLIP", "INDIA_VIX_SPIKE") or vix > 22
        prio_int = _PRIORITY_INT.get(priority, -1)
        if priority == "URGENT" and _is_regime_event:
            prio_int = 2

        payload: dict = {
            "token":   app_token,
            "user":    user_key,
            "title":   title,
            "message": message,
            "priority": prio_int,
            "sound":   SOUND_MAP.get(priority, "none"),
        }
        # priority=2 requires retry + expire fields
        if prio_int == 2:
            payload["retry"] = 30
            payload["expire"] = 3600

        try:
            resp = requests.post(API_URL, data=payload, timeout=10)
            ok = resp.status_code == 200
            if not ok:
                log.warning("pushover send failed status=%d body=%s", resp.status_code, resp.text[:200])
            return ok
        except Exception:
            log.exception("pushover send exception")
            return False
