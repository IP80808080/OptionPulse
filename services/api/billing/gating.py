"""
SubscriberGate — status gating at the data-access layer (B-CMP-3, ADR-0003).

Every data endpoint must call check() before serving real-time or
subscriber-only content. Returns FREE on any failure — always fails closed.
"""
from __future__ import annotations

import logging

from .models import SubscriberStatus

log = logging.getLogger(__name__)


class SubscriberGate:
    """
    Check the current subscriber status for a user by querying the latest
    row in status_attestations. Latest row wins — corrections are forward-only.
    """

    def __init__(self, db_conn) -> None:
        self._db = db_conn

    def check(self, user_id: str) -> SubscriberStatus:
        """Return subscriber status for user_id; FREE if unknown or on error."""
        try:
            row = self._query_latest(user_id)
            if row is None:
                return SubscriberStatus.FREE
            return SubscriberStatus(row)
        except Exception as exc:
            log.error("gating check failed  user=%s  err=%s", user_id, exc)
            return SubscriberStatus.FREE  # fail closed — never grant access on error

    def is_subscriber(self, user_id: str) -> bool:
        return self.check(user_id) != SubscriberStatus.FREE

    def is_nonpro(self, user_id: str) -> bool:
        return self.check(user_id) == SubscriberStatus.NONPRO

    def is_pro(self, user_id: str) -> bool:
        return self.check(user_id) == SubscriberStatus.PRO

    def _query_latest(self, user_id: str) -> str | None:
        cur = self._db.cursor()
        cur.execute(
            """
            SELECT status
            FROM status_attestations
            WHERE user_id = %s
            ORDER BY attested_at DESC
            LIMIT 1
            """,
            (user_id,),
        )
        row = cur.fetchone()
        return row[0] if row is not None else None
