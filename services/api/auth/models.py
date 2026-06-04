"""
Auth domain models.

AuthUser        — internal user record (Authentik subject + linked identities).
LinkedIdentity  — external OAuth identity linked to an AuthUser.
OIDCTokenData   — parsed claims from an Authentik ID token / userinfo response.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class AuthUser:
    user_id: str          # Authentik subject (sub claim)
    email: str
    username: str
    discord_id: str = ""  # populated after Discord identity is linked


@dataclass
class LinkedIdentity:
    user_id: str
    provider: str         # 'discord'
    external_id: str
    username: str         # e.g. "user" (new Discord names) or "user#1234" (legacy)
    metadata: dict = field(default_factory=dict)


@dataclass
class OIDCTokenData:
    sub: str              # Authentik user ID
    email: str
    preferred_username: str
    groups: list = field(default_factory=list)
