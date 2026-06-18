"""dhan — MONITOR tier, file-token. 24h JWT (repo docstring '30d' is stale).

Monitor-only by default: jugaad tracks the 24h freshness and pings you to paste a
fresh dhan_token. Dhan also mandates a static IP from Jan 2026 for all API access,
so we deliberately keep it off the auto-refresh critical path (Upstox extended
token is the always-on standby instead).
"""

from __future__ import annotations

from .base import BaseRefresher, RefreshResult


class DhanRefresher(BaseRefresher):
    async def refresh(self) -> RefreshResult:
        return RefreshResult.disabled(
            "dhan: monitor-only — 24h JWT, static-IP gated (Jan 2026); paste dhan_token"
        )
