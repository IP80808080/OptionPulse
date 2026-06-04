"""
FilterStore — per-user alert filter persistence (user_filters table).

S3.1 loaded filters from env vars. This module lands the full per-user
persistence referenced in services/delivery/models.py.
"""
from __future__ import annotations

import json
import logging
from typing import List

log = logging.getLogger(__name__)


class FilterStore:

    def __init__(self, db_conn) -> None:
        self._db = db_conn

    def get_filters(self, user_id: str) -> List[dict]:
        """Return all alert filter configs for user_id as raw dicts."""
        cur = self._db.cursor()
        cur.execute(
            "SELECT config FROM user_filters WHERE user_id = %s ORDER BY id",
            (user_id,),
        )
        return [json.loads(row[0]) for row in cur.fetchall()]

    def save_filter(self, user_id: str, filter_id: str, config: dict) -> None:
        cur = self._db.cursor()
        cur.execute(
            """
            INSERT INTO user_filters (user_id, filter_id, config)
            VALUES (%s, %s, %s)
            ON CONFLICT (user_id, filter_id)
            DO UPDATE SET config = EXCLUDED.config, updated_at = NOW()
            """,
            (user_id, filter_id, json.dumps(config)),
        )
        self._db.commit()
        log.info("filter saved  user=%s  filter_id=%s", user_id, filter_id)

    def delete_filter(self, user_id: str, filter_id: str) -> None:
        cur = self._db.cursor()
        cur.execute(
            "DELETE FROM user_filters WHERE user_id = %s AND filter_id = %s",
            (user_id, filter_id),
        )
        self._db.commit()
        log.info("filter deleted  user=%s  filter_id=%s", user_id, filter_id)
