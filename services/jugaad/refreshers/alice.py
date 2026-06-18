"""alice — MONITOR tier, self-auth. Held back until the SDK is fixed.

The repo's adapter imports the abandoned `alice_blue` package; the working path is
`ant-pya3` (API key is emailed once). Until that swap lands, jugaad only monitors
Alice and never attempts an automated login (which could lock the account).
"""

from __future__ import annotations

from .base import BaseRefresher, RefreshResult


class AliceRefresher(BaseRefresher):
    async def refresh(self) -> RefreshResult:
        return RefreshResult.disabled(
            "alice: monitor-only — SDK fix required (alice_blue → ant-pya3) before automation"
        )
