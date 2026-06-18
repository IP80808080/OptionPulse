"""kite — MONITOR tier, file-token. Primary feed.

Default path is MONITOR + push-to-paste: jugaad tracks freshness and pings you to
paste a fresh kite_token (the ToS-safe path). The unofficial headless mint
(requests + pyotp simulating the 2FA flow) is GATED OFF behind
KITE_HEADLESS_LOGIN_ENABLED because it is ToS-gray and a ban cascades to the PAID
product (PRB-008). When explicitly enabled it logs in headlessly, captures the
single-use request_token, mints the daily access_token via KiteConnect, and writes
it atomically with a signed meta whose expiry is the next 06:00 IST cutoff.
"""

from __future__ import annotations

import asyncio
import os

from .. import secrets
from ..status import compute_expires_at, now_utc
from .base import BaseRefresher, CredentialError, RefreshResult, TransientError

_LOGIN_URL = "https://kite.zerodha.com/api/login"
_TWOFA_URL = "https://kite.zerodha.com/api/twofa"


def _headless_enabled() -> bool:
    return os.environ.get("KITE_HEADLESS_LOGIN_ENABLED", "").strip().lower() in ("1", "true", "yes")


class KiteRefresher(BaseRefresher):
    async def refresh(self) -> RefreshResult:
        if not _headless_enabled():
            return RefreshResult.disabled(
                "kite: headless mint disabled (PRB-008) — paste a fresh kite_token"
            )
        try:
            import pyotp
            import requests  # noqa: F401
            from kiteconnect import KiteConnect
        except Exception:
            return RefreshResult.sdk_absent("kite")

        for name in ("kite_userid", "kite_password", "kite_totp", "kite_api_key", "kite_api_secret"):
            if not secrets.has_secret(name):
                return RefreshResult.disabled(f"kite: headless enabled but {name} not present")

        try:
            token = await asyncio.to_thread(self._headless_mint, KiteConnect, pyotp)
        except (CredentialError, TransientError):
            raise
        except Exception as exc:
            raise _classify(exc) from exc

        expires_at = compute_expires_at(self.spec, now_utc())
        secrets.write_token("kite_token", token, broker="kite", expires_at=expires_at, source="jugaad")
        return RefreshResult(True, "kite: headless session minted", True, secrets.fingerprint(token))

    def _headless_mint(self, KiteConnect, pyotp) -> str:
        import requests

        userid = secrets.read_secret("kite_userid")
        password = secrets.read_secret("kite_password")
        totp_seed = secrets.read_secret("kite_totp")
        api_key = secrets.read_secret("kite_api_key")
        api_secret = secrets.read_secret("kite_api_secret")

        sess = requests.Session()
        r1 = sess.post(_LOGIN_URL, data={"user_id": userid, "password": password}, timeout=15)
        r1.raise_for_status()
        request_id = r1.json()["data"]["request_id"]

        otp = pyotp.TOTP(totp_seed).now()
        r2 = sess.post(
            _TWOFA_URL,
            data={"user_id": userid, "request_id": request_id, "twofa_value": otp},
            timeout=15,
        )
        r2.raise_for_status()

        kite = KiteConnect(api_key=api_key)
        # Follow the connect redirect to capture the single-use request_token.
        resp = sess.get(kite.login_url(), allow_redirects=True, timeout=15)
        from urllib.parse import parse_qs, urlparse

        qs = parse_qs(urlparse(resp.url).query)
        request_token = (qs.get("request_token") or [""])[0]
        if not request_token:
            raise CredentialError("kite: request_token not in redirect")

        data = kite.generate_session(request_token, api_secret=api_secret)
        return data["access_token"]


def _classify(exc: Exception) -> Exception:
    msg = str(exc).lower()
    if any(k in msg for k in ("password", "totp", "invalid", "unauthor", "403", "denied", "two-fa", "twofa")):
        return CredentialError(type(exc).__name__)
    return TransientError(type(exc).__name__)
