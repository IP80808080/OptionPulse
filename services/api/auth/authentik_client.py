"""
AuthentikClient — OIDC authorization code flow against the Authentik IdP.

Authentik is the primary identity provider (docker-compose: authentik + authentik-worker).
Tokens are validated via the userinfo endpoint to avoid local key management complexity.
"""
from __future__ import annotations

import logging
import secrets
import urllib.parse
from dataclasses import dataclass

import httpx

from .config import AuthConfig
from .models import OIDCTokenData

log = logging.getLogger(__name__)

_SCOPES = "openid email profile"


@dataclass
class TokenResponse:
    access_token: str
    id_token: str
    token_type: str
    expires_in: int


class AuthentikClient:
    def __init__(self, cfg: AuthConfig) -> None:
        self._cfg = cfg
        self._base = cfg.authentik_url.rstrip("/")

    def authorization_url(
        self, state: str, redirect_uri: str, code_challenge: str | None = None
    ) -> str:
        """Return the Authentik OIDC authorization URL for the auth-code flow.

        When ``code_challenge`` is supplied the URL carries the PKCE (S256) challenge
        (ADR-0025 BFF flow); omitting it preserves the plain confidential-client flow."""
        params = {
            "response_type": "code",
            "client_id": self._cfg.authentik_client_id,
            "redirect_uri": redirect_uri,
            "scope": _SCOPES,
            "state": state,
        }
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        qs = urllib.parse.urlencode(params)
        return f"{self._base}/application/o/authorize/?{qs}"

    def exchange_code(
        self, code: str, redirect_uri: str, code_verifier: str | None = None
    ) -> TokenResponse:
        """Exchange an authorization code for tokens (token endpoint).

        ``code_verifier`` completes the PKCE exchange when present. The client_secret
        and the resulting tokens stay server-side (B-SEC-1)."""
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": self._cfg.authentik_client_id,
            "client_secret": self._cfg.authentik_client_secret,
        }
        if code_verifier:
            data["code_verifier"] = code_verifier
        resp = httpx.post(
            f"{self._base}/application/o/token/",
            data=data,
            timeout=10,
        )
        resp.raise_for_status()
        payload = resp.json()
        return TokenResponse(
            access_token=payload["access_token"],
            id_token=payload.get("id_token", ""),
            token_type=payload.get("token_type", "Bearer"),
            expires_in=int(payload.get("expires_in", 3600)),
        )

    def userinfo(self, access_token: str) -> OIDCTokenData:
        """Fetch user claims from the Authentik userinfo endpoint."""
        resp = httpx.get(
            f"{self._base}/application/o/userinfo/",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
        resp.raise_for_status()
        claims = resp.json()
        return OIDCTokenData(
            sub=claims["sub"],
            email=claims.get("email", ""),
            preferred_username=claims.get("preferred_username", ""),
            groups=claims.get("groups", []),
        )

    def introspect(self, token: str) -> bool:
        """Return True if the token is active (introspection endpoint)."""
        try:
            resp = httpx.post(
                f"{self._base}/application/o/introspect/",
                data={
                    "token": token,
                    "client_id": self._cfg.authentik_client_id,
                    "client_secret": self._cfg.authentik_client_secret,
                },
                timeout=5,
            )
            if resp.status_code != 200:
                return False
            return bool(resp.json().get("active", False))
        except Exception as exc:
            log.error("token introspection failed: %s", exc)
            return False

    @staticmethod
    def generate_state() -> str:
        """Cryptographically random state parameter for CSRF protection."""
        return secrets.token_urlsafe(32)
