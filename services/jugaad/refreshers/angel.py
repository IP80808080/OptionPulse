"""angel — validate-by-login (headless TOTP). AUTO tier, self-auth class.

Reuses AngelOneAdapter._login (services/.../adapters/angel.py) so jugaad and the
live feed share one auth path. No token file is written; on success the manager
publishes a reauth signal and the adapter re-logs in. Data-only login.
"""

from __future__ import annotations

import asyncio

from .. import secrets
from .base import BaseRefresher, CredentialError, RefreshResult, TransientError


class AngelRefresher(BaseRefresher):
    async def refresh(self) -> RefreshResult:
        try:
            from services.ingestion.market_data.adapters.angel import AngelOneAdapter
        except Exception:
            return RefreshResult.sdk_absent("angel")
        try:
            import pyotp  # noqa: F401  (presence check)
        except Exception:
            return RefreshResult.sdk_absent("angel")

        try:
            api_key = secrets.read_secret("angel_api_key")
            client_id = secrets.read_secret("angel_client_id")
        except secrets.SecretError as exc:
            raise CredentialError(str(exc)) from exc

        adapter = AngelOneAdapter(api_key=api_key, client_id=client_id)

        def _do_login() -> None:
            adapter._login()  # raises on bad creds / TOTP

        try:
            await asyncio.to_thread(_do_login)
        except Exception as exc:
            raise _classify(exc) from exc

        if not getattr(adapter, "_auth_token", None):
            raise CredentialError("angel login returned no jwtToken")
        return RefreshResult(True, "angel: headless TOTP login validated", False)


def _classify(exc: Exception) -> Exception:
    msg = str(exc).lower()
    if any(k in msg for k in ("invalid", "totp", "password", "denied", "unauthor", "credential")):
        return CredentialError(type(exc).__name__)
    return TransientError(type(exc).__name__)
