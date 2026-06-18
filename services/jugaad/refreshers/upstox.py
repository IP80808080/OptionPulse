"""upstox — validate the 1-year read-only extended token. AUTO tier, file-token.

The extended token is placed once (it lasts ~1 year, is read-only, needs no daily
login and no static IP — the zero-hassle standby). jugaad does NOT mint it; it
validates it with a cheap authenticated call and (re)seals the sidecar meta so the
status flips from UNVERIFIED to OK.
"""

from __future__ import annotations

import asyncio

from .. import secrets
from ..status import compute_expires_at, now_utc
from .base import BaseRefresher, CredentialError, RefreshResult, TransientError


class UpstoxRefresher(BaseRefresher):
    async def refresh(self) -> RefreshResult:
        token = secrets.read_token(self.spec.token_secret or "")
        if not token:
            return RefreshResult.disabled(
                "upstox: no extended token present — bootstrap (place 1-yr token)"
            )

        try:
            import upstox_client  # noqa: F401
        except Exception:
            # Can't actively validate without the SDK; still (re)seal meta so a
            # freshly-placed token isn't stuck UNVERIFIED.
            self._reseal(token)
            return RefreshResult(True, "upstox: token sealed (sdk absent — not live-checked)", False)

        try:
            ok = await asyncio.to_thread(self._live_check, token)
        except Exception as exc:
            raise _classify(exc) from exc

        if not ok:
            raise CredentialError("upstox: extended token rejected — re-place required")
        self._reseal(token)
        return RefreshResult(True, "upstox: extended token valid", False)

    def _live_check(self, token: str) -> bool:
        import upstox_client

        cfg = upstox_client.Configuration()
        cfg.access_token = token
        api = upstox_client.UserApi(upstox_client.ApiClient(cfg))
        api.get_profile(api_version="2.0")  # raises on 401
        return True

    def _reseal(self, token: str) -> None:
        meta = secrets.read_meta(self.spec.token_secret or "")
        if meta and meta.get("fingerprint") == secrets.fingerprint(token):
            return  # already sealed; keep original issued_at
        expires_at = compute_expires_at(self.spec, now_utc())
        secrets.write_token(
            self.spec.token_secret or "upstox_token",
            token,
            broker="upstox",
            expires_at=expires_at,
            source="manual+sealed",
        )


def _classify(exc: Exception) -> Exception:
    msg = str(exc).lower()
    if any(k in msg for k in ("401", "unauthor", "invalid", "expired", "denied")):
        return CredentialError(type(exc).__name__)
    return TransientError(type(exc).__name__)
