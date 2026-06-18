"""shoonya — validate-by-login (headless TOTP). AUTO tier, self-auth class.

Reuses ShoonyaAdapter._login. No token file; success → reauth signal. Data-only.
"""

from __future__ import annotations

import asyncio

from .base import BaseRefresher, CredentialError, RefreshResult, TransientError


class ShoonyaRefresher(BaseRefresher):
    async def refresh(self) -> RefreshResult:
        try:
            from services.ingestion.market_data.adapters.shoonya import ShoonyaAdapter
        except Exception:
            return RefreshResult.sdk_absent("shoonya")
        try:
            import pyotp  # noqa: F401
        except Exception:
            return RefreshResult.sdk_absent("shoonya")

        adapter = ShoonyaAdapter()

        def _do_login() -> None:
            adapter._login()

        try:
            await asyncio.to_thread(_do_login)
        except Exception as exc:
            raise _classify(exc) from exc

        return RefreshResult(True, "shoonya: headless TOTP login validated", False)


def _classify(exc: Exception) -> Exception:
    msg = str(exc).lower()
    if any(k in msg for k in ("invalid", "totp", "password", "denied", "unauthor", "credential")):
        return CredentialError(type(exc).__name__)
    return TransientError(type(exc).__name__)
