"""
AuthConfig — auth service settings from environment.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class AuthConfig:
    authentik_url: str
    authentik_client_id: str
    authentik_client_secret: str
    discord_client_id: str
    discord_client_secret: str
    discord_redirect_uri: str
    postgres_dsn: str

    @classmethod
    def from_env(cls) -> "AuthConfig":
        return cls(
            authentik_url=os.environ.get("AUTHENTIK_URL", "http://localhost:9100"),
            authentik_client_id=os.environ.get("AUTHENTIK_CLIENT_ID", ""),
            authentik_client_secret=os.environ.get("AUTHENTIK_CLIENT_SECRET", ""),
            discord_client_id=os.environ.get("DISCORD_CLIENT_ID", ""),
            discord_client_secret=os.environ.get("DISCORD_CLIENT_SECRET", ""),
            discord_redirect_uri=os.environ.get("DISCORD_REDIRECT_URI", ""),
            postgres_dsn=os.environ.get(
                "DATABASE_URL",
                "postgresql://optionpulse:change_me@localhost:5432/optionpulse",
            ),
        )
