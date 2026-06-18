"""fyers — MONITOR tier, file-token. 1d access / 15d refresh_token + PIN.

Monitor-only by default. If a 15-day refresh_token + PIN are present, a forced
refresh can mint a fresh daily access_token via the refresh-token grant
(appIdHash = sha256(app_id:api_secret)). Kept off the auto path because the
refresh_token itself needs a manual re-login every ~15 days.
"""

from __future__ import annotations

import asyncio
import hashlib

from .. import secrets
from ..status import compute_expires_at, now_utc
from .base import BaseRefresher, CredentialError, RefreshResult, TransientError

_REFRESH_URL = "https://api-t1.fyers.in/api/v3/validate-refresh-token"
_REQUIRED = ("fyers_refresh_token", "fyers_pin", "fyers_api_key", "fyers_api_secret")


class FyersRefresher(BaseRefresher):
    async def refresh(self) -> RefreshResult:
        if not secrets.has_all(_REQUIRED):
            return RefreshResult.disabled(
                "fyers: monitor-only — refresh_token/pin not present; paste fyers_token"
            )
        try:
            import requests  # noqa: F401
        except Exception:
            return RefreshResult.sdk_absent("fyers")

        try:
            token = await asyncio.to_thread(self._mint)
        except (CredentialError, TransientError):
            raise
        except Exception as exc:
            raise _classify(exc) from exc

        expires_at = compute_expires_at(self.spec, now_utc())
        secrets.write_token("fyers_token", token, broker="fyers", expires_at=expires_at, source="jugaad")
        return RefreshResult(True, "fyers: access token minted from refresh_token", True,
                             secrets.fingerprint(token))

    def _mint(self) -> str:
        import requests

        app_id = secrets.read_secret("fyers_api_key")
        api_secret = secrets.read_secret("fyers_api_secret")
        refresh_token = secrets.read_secret("fyers_refresh_token")
        pin = secrets.read_secret("fyers_pin")

        app_id_hash = hashlib.sha256(f"{app_id}:{api_secret}".encode()).hexdigest()
        resp = requests.post(
            _REFRESH_URL,
            json={
                "grant_type": "refresh_token",
                "appIdHash": app_id_hash,
                "refresh_token": refresh_token,
                "pin": pin,
            },
            timeout=15,
        )
        resp.raise_for_status()
        body = resp.json()
        token = body.get("access_token")
        if not token:
            raise CredentialError(f"fyers: no access_token (s={body.get('s')})")
        return token


def _classify(exc: Exception) -> Exception:
    msg = str(exc).lower()
    if any(k in msg for k in ("invalid", "pin", "expired", "unauthor", "403", "denied")):
        return CredentialError(type(exc).__name__)
    return TransientError(type(exc).__name__)
