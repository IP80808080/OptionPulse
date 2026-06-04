"""
ComplianceStore — append-only writes to status_attestations and audit_log.

These are compliance records (B-CMP-2, ADR-0003). No UPDATE or DELETE path
exists in this module. Status corrections are made by inserting a new row;
the latest row wins when the gate queries.
"""
from __future__ import annotations

import json
import logging

from .models import StatusAttestation

log = logging.getLogger(__name__)


class ComplianceStore:

    def __init__(self, db_conn) -> None:
        self._db = db_conn

    def record_attestation(self, att: StatusAttestation) -> None:
        """Append a status attestation. Never updates existing rows."""
        cur = self._db.cursor()
        cur.execute(
            """
            INSERT INTO status_attestations
                (user_id, status, source, stripe_customer_id, metadata)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                att.user_id,
                att.status.value,
                att.source,
                att.stripe_customer_id or None,
                json.dumps(att.metadata),
            ),
        )
        self._db.commit()
        log.info(
            "attestation recorded  user=%s  status=%s  source=%s",
            att.user_id,
            att.status.value,
            att.source,
        )

    def audit(
        self,
        action: str,
        user_id: str = "",
        actor: str = "system",
        details: dict | None = None,
    ) -> None:
        """Append an audit log entry. Never updates existing rows."""
        cur = self._db.cursor()
        cur.execute(
            """
            INSERT INTO audit_log (user_id, action, actor, details)
            VALUES (%s, %s, %s, %s)
            """,
            (user_id or None, action, actor, json.dumps(details or {})),
        )
        self._db.commit()
