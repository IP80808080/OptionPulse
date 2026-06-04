"""
DiscordOAuth — link a Discord identity to an already-authenticated Authentik user.

Discord is an identity-linking layer only (not the primary IdP). After the user
logs in via Authentik, they visit /auth/discord/link to attach their Discord
account so delivery can route alerts to their Discord DMs.
"""
from __future__ import annotations

import logging
import secrets
import urllib.parse
from dataclasses import dataclass

import httpx

from .config import AuthConfig
from .models import LinkedIdentity

log = logging.getLogger(__name__)

_DISCORD_API = "https://discord.com/api/v10"
_SCOPES = "identify email"


@dataclass
class DiscordUser:
    id: str
    username: str
    discriminator: str
    email: str = ""

    @property
    def tag(self) -> str:
        # Discord migrated to unique usernames (discriminator="0").
        if self.discriminator == "0":
            return self.username
        return f"{self.username}#{self.discriminator}"


class DiscordOAuth:
    """
    OAuth2 flow for linking a Discord account to an authenticated user.
    The caller must already hold a validated Authentik session — this does
    not authenticate; it only appends a linked identity record.
    """

    def __init__(self, cfg: AuthConfig) -> None:
        self._cfg = cfg

    def authorization_url(self, state: str) -> str:
        """Return the Discord OAuth2 authorization URL."""
        params = {
            "response_type": "code",
            "client_id": self._cfg.discord_client_id,
            "scope": _SCOPES,
            "state": state,
            "redirect_uri": self._cfg.discord_redirect_uri,
        }
        qs = urllib.parse.urlencode(params)
        return f"https://discord.com/oauth2/authorize?{qs}"

    def exchange_code(self, code: str) -> DiscordUser:
        """Exchange authorization code → access token → Discord user."""
        token_resp = httpx.post(
            f"{_DISCORD_API}/oauth2/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._cfg.discord_redirect_uri,
                "client_id": self._cfg.discord_client_id,
                "client_secret": self._cfg.discord_client_secret,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=10,
        )
        token_resp.raise_for_status()
        access_token = token_resp.json()["access_token"]

        user_resp = httpx.get(
            f"{_DISCORD_API}/users/@me",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
        user_resp.raise_for_status()
        u = user_resp.json()
        return DiscordUser(
            id=u["id"],
            username=u["username"],
            discriminator=u.get("discriminator", "0"),
            email=u.get("email", ""),
        )

    def to_linked_identity(self, user_id: str, discord_user: DiscordUser) -> LinkedIdentity:
        return LinkedIdentity(
            user_id=user_id,
            provider="discord",
            external_id=discord_user.id,
            username=discord_user.tag,
        )

    @staticmethod
    def generate_state() -> str:
        return secrets.token_urlsafe(32)
