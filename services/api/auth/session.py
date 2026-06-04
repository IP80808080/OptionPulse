"""
SessionStore — persist auth users and linked identities in Postgres.

Exposes upsert_user(), link_identity(), and get_user_by_discord_id()
so the delivery service can route alerts to Discord DMs without a separate lookup.
"""
from __future__ import annotations

import logging
from typing import Optional

from .models import AuthUser, LinkedIdentity

log = logging.getLogger(__name__)


class SessionStore:
    """
    Thin Postgres wrapper for auth state (users + linked_identities tables).
    Uses the same DB connection as the billing service (shared Postgres pool).
    """

    def __init__(self, db_conn) -> None:
        self._db = db_conn

    def upsert_user(self, user: AuthUser) -> None:
        """Insert or update a user record from Authentik OIDC claims."""
        cur = self._db.cursor()
        cur.execute(
            """
            INSERT INTO users (user_id, email, username)
            VALUES (%s, %s, %s)
            ON CONFLICT (user_id) DO UPDATE
              SET email = EXCLUDED.email,
                  username = EXCLUDED.username,
                  updated_at = NOW()
            """,
            (user.user_id, user.email, user.username),
        )
        self._db.commit()

    def link_identity(self, identity: LinkedIdentity) -> None:
        """Upsert a linked external identity (e.g. Discord) for a user."""
        cur = self._db.cursor()
        cur.execute(
            """
            INSERT INTO linked_identities (user_id, provider, external_id, username)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (user_id, provider) DO UPDATE
              SET external_id = EXCLUDED.external_id,
                  username = EXCLUDED.username,
                  updated_at = NOW()
            """,
            (identity.user_id, identity.provider, identity.external_id, identity.username),
        )
        self._db.commit()

    def get_user(self, user_id: str) -> Optional[AuthUser]:
        """Return the AuthUser for user_id, including discord_id if linked."""
        cur = self._db.cursor()
        cur.execute(
            "SELECT user_id, email, username FROM users WHERE user_id = %s",
            (user_id,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        cur.execute(
            "SELECT external_id FROM linked_identities WHERE user_id = %s AND provider = 'discord'",
            (user_id,),
        )
        discord_row = cur.fetchone()
        return AuthUser(
            user_id=row[0],
            email=row[1],
            username=row[2],
            discord_id=discord_row[0] if discord_row else "",
        )

    def get_user_by_discord_id(self, discord_id: str) -> Optional[AuthUser]:
        """Resolve a Discord snowflake ID to an internal AuthUser."""
        cur = self._db.cursor()
        cur.execute(
            """
            SELECT u.user_id, u.email, u.username
            FROM users u
            JOIN linked_identities li
              ON li.user_id = u.user_id AND li.provider = 'discord'
            WHERE li.external_id = %s
            """,
            (discord_id,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        return AuthUser(
            user_id=row[0],
            email=row[1],
            username=row[2],
            discord_id=discord_id,
        )
