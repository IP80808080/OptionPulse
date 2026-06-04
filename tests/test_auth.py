"""
Unit tests for S3.3 — Auth (Authentik) + Discord OAuth linking.

Covers:
- AuthConfig: loads from environment
- OIDCTokenData / AuthUser / LinkedIdentity model values
- AuthentikClient: authorization_url builds correct params, generate_state is random
- AuthentikClient: userinfo parses claims, introspect returns False on HTTP error
- DiscordUser.tag: new-style (discriminator=0) vs legacy (username#discriminator)
- DiscordOAuth: authorization_url builds correct params, to_linked_identity mapping
- SessionStore: upsert_user, link_identity, get_user (with + without discord), get_user_by_discord_id
"""
from __future__ import annotations

import os
import urllib.parse
from unittest.mock import MagicMock, patch

import pytest

from services.api.auth.config import AuthConfig
from services.api.auth.models import AuthUser, LinkedIdentity, OIDCTokenData
from services.api.auth.authentik_client import AuthentikClient, TokenResponse
from services.api.auth.discord_oauth import DiscordOAuth, DiscordUser
from services.api.auth.session import SessionStore


# ── helpers ────────────────────────────────────────────────────────────────────

def _cfg(**kwargs):
    defaults = dict(
        authentik_url="http://auth.local:9100",
        authentik_client_id="op-client",
        authentik_client_secret="secret",
        discord_client_id="disc123",
        discord_client_secret="disc_secret",
        discord_redirect_uri="http://localhost:8000/auth/discord/callback",
        postgres_dsn="postgresql://localhost/test",
    )
    defaults.update(kwargs)
    return AuthConfig(**defaults)


def _conn(fetchone=None, fetchall=None):
    cur = MagicMock()
    cur.fetchone.return_value = fetchone
    cur.fetchall.return_value = fetchall or []
    conn = MagicMock()
    conn.cursor.return_value = cur
    return conn


# ── AuthConfig ─────────────────────────────────────────────────────────────────

def test_auth_config_from_env():
    env = {
        "AUTHENTIK_URL": "http://auth:9100",
        "AUTHENTIK_CLIENT_ID": "myapp",
        "AUTHENTIK_CLIENT_SECRET": "s3cr3t",
        "DISCORD_CLIENT_ID": "d123",
        "DISCORD_CLIENT_SECRET": "dsec",
        "DISCORD_REDIRECT_URI": "http://localhost/cb",
        "DATABASE_URL": "postgresql://localhost/mydb",
    }
    with patch.dict(os.environ, env, clear=False):
        cfg = AuthConfig.from_env()
    assert cfg.authentik_url == "http://auth:9100"
    assert cfg.authentik_client_id == "myapp"
    assert cfg.discord_client_id == "d123"
    assert cfg.postgres_dsn == "postgresql://localhost/mydb"


def test_auth_config_defaults():
    env = {}
    with patch.dict(os.environ, env, clear=True):
        cfg = AuthConfig.from_env()
    assert cfg.authentik_url == "http://localhost:9100"
    assert "optionpulse" in cfg.postgres_dsn


# ── Models ─────────────────────────────────────────────────────────────────────

def test_auth_user_defaults():
    u = AuthUser(user_id="abc", email="a@b.com", username="alice")
    assert u.discord_id == ""


def test_linked_identity_fields():
    li = LinkedIdentity(user_id="u1", provider="discord", external_id="99", username="alice")
    assert li.provider == "discord"
    assert li.metadata == {}


def test_oidc_token_data_groups_default():
    td = OIDCTokenData(sub="s", email="e@e.com", preferred_username="user")
    assert td.groups == []


# ── AuthentikClient ────────────────────────────────────────────────────────────

def test_authorization_url_params():
    cfg = _cfg()
    client = AuthentikClient(cfg)
    url = client.authorization_url(state="mystate", redirect_uri="http://localhost/cb")
    parsed = urllib.parse.urlparse(url)
    qs = urllib.parse.parse_qs(parsed.query)
    assert qs["response_type"] == ["code"]
    assert qs["client_id"] == ["op-client"]
    assert qs["state"] == ["mystate"]
    assert qs["redirect_uri"] == ["http://localhost/cb"]
    assert "openid" in qs["scope"][0]
    assert parsed.scheme == "http"
    assert "auth.local" in parsed.netloc


def test_authorization_url_trailing_slash_stripped():
    cfg = _cfg(authentik_url="http://auth.local:9100/")
    client = AuthentikClient(cfg)
    url = client.authorization_url(state="s", redirect_uri="http://x/cb")
    assert "/application/o/authorize/?" in url


def test_generate_state_is_random():
    s1 = AuthentikClient.generate_state()
    s2 = AuthentikClient.generate_state()
    assert s1 != s2
    assert len(s1) >= 32


def test_userinfo_parses_claims():
    cfg = _cfg()
    client = AuthentikClient(cfg)
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "sub": "user-123",
        "email": "alice@example.com",
        "preferred_username": "alice",
        "groups": ["retail"],
    }
    mock_resp.raise_for_status = MagicMock()
    with patch("httpx.get", return_value=mock_resp):
        token_data = client.userinfo("tok_abc")
    assert token_data.sub == "user-123"
    assert token_data.email == "alice@example.com"
    assert token_data.preferred_username == "alice"
    assert "retail" in token_data.groups


def test_userinfo_missing_groups_defaults_empty():
    cfg = _cfg()
    client = AuthentikClient(cfg)
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"sub": "u1", "email": "x@y.com", "preferred_username": "x"}
    with patch("httpx.get", return_value=mock_resp):
        td = client.userinfo("tok")
    assert td.groups == []


def test_introspect_returns_true_when_active():
    cfg = _cfg()
    client = AuthentikClient(cfg)
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"active": True}
    with patch("httpx.post", return_value=mock_resp):
        assert client.introspect("tok") is True


def test_introspect_returns_false_on_http_error():
    cfg = _cfg()
    client = AuthentikClient(cfg)
    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.json.return_value = {"active": False}
    with patch("httpx.post", return_value=mock_resp):
        assert client.introspect("bad_tok") is False


def test_introspect_returns_false_on_exception():
    cfg = _cfg()
    client = AuthentikClient(cfg)
    with patch("httpx.post", side_effect=Exception("connection refused")):
        assert client.introspect("tok") is False


def test_exchange_code_returns_token_response():
    cfg = _cfg()
    client = AuthentikClient(cfg)
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "access_token": "at_abc",
        "id_token": "it_abc",
        "token_type": "Bearer",
        "expires_in": 3600,
    }
    with patch("httpx.post", return_value=mock_resp):
        tr = client.exchange_code(code="code123", redirect_uri="http://x/cb")
    assert tr.access_token == "at_abc"
    assert tr.expires_in == 3600


# ── DiscordUser ────────────────────────────────────────────────────────────────

def test_discord_user_tag_new_style():
    u = DiscordUser(id="1", username="alice", discriminator="0")
    assert u.tag == "alice"


def test_discord_user_tag_legacy():
    u = DiscordUser(id="1", username="alice", discriminator="1234")
    assert u.tag == "alice#1234"


# ── DiscordOAuth ───────────────────────────────────────────────────────────────

def test_discord_authorization_url_params():
    cfg = _cfg()
    oauth = DiscordOAuth(cfg)
    url = oauth.authorization_url(state="st123")
    parsed = urllib.parse.urlparse(url)
    qs = urllib.parse.parse_qs(parsed.query)
    assert qs["client_id"] == ["disc123"]
    assert qs["state"] == ["st123"]
    assert "identify" in qs["scope"][0]
    assert qs["redirect_uri"] == ["http://localhost:8000/auth/discord/callback"]


def test_discord_generate_state_is_random():
    s1 = DiscordOAuth.generate_state()
    s2 = DiscordOAuth.generate_state()
    assert s1 != s2


def test_to_linked_identity_mapping():
    cfg = _cfg()
    oauth = DiscordOAuth(cfg)
    discord_user = DiscordUser(id="99887", username="bob", discriminator="0")
    li = oauth.to_linked_identity("user-abc", discord_user)
    assert li.user_id == "user-abc"
    assert li.provider == "discord"
    assert li.external_id == "99887"
    assert li.username == "bob"


def test_exchange_code_fetches_user():
    cfg = _cfg()
    oauth = DiscordOAuth(cfg)
    token_mock = MagicMock()
    token_mock.raise_for_status = MagicMock()
    token_mock.json.return_value = {"access_token": "discord_tok"}
    user_mock = MagicMock()
    user_mock.raise_for_status = MagicMock()
    user_mock.json.return_value = {
        "id": "12345",
        "username": "alice",
        "discriminator": "0",
        "email": "alice@discord.com",
    }
    with patch("httpx.post", return_value=token_mock), \
         patch("httpx.get", return_value=user_mock):
        user = oauth.exchange_code("code_xyz")
    assert user.id == "12345"
    assert user.tag == "alice"
    assert user.email == "alice@discord.com"


# ── SessionStore ───────────────────────────────────────────────────────────────

def test_upsert_user_executes_insert():
    conn = _conn()
    store = SessionStore(conn)
    user = AuthUser(user_id="u1", email="a@b.com", username="alice")
    store.upsert_user(user)
    conn.cursor().execute.assert_called_once()
    conn.commit.assert_called_once()


def test_link_identity_executes_insert():
    conn = _conn()
    store = SessionStore(conn)
    li = LinkedIdentity(user_id="u1", provider="discord", external_id="99", username="alice")
    store.link_identity(li)
    conn.cursor().execute.assert_called_once()
    conn.commit.assert_called_once()


def test_get_user_returns_none_when_missing():
    conn = _conn(fetchone=None)
    store = SessionStore(conn)
    assert store.get_user("unknown") is None


def test_get_user_without_discord():
    conn = MagicMock()
    cur = MagicMock()
    conn.cursor.return_value = cur
    # first fetchone: users row; second fetchone: no discord linked
    cur.fetchone.side_effect = [("u1", "a@b.com", "alice"), None]
    store = SessionStore(conn)
    user = store.get_user("u1")
    assert user is not None
    assert user.user_id == "u1"
    assert user.discord_id == ""


def test_get_user_with_discord_linked():
    conn = MagicMock()
    cur = MagicMock()
    conn.cursor.return_value = cur
    cur.fetchone.side_effect = [("u1", "a@b.com", "alice"), ("disc_999",)]
    store = SessionStore(conn)
    user = store.get_user("u1")
    assert user.discord_id == "disc_999"


def test_get_user_by_discord_id_returns_none_when_missing():
    conn = _conn(fetchone=None)
    store = SessionStore(conn)
    assert store.get_user_by_discord_id("unknown_disc") is None


def test_get_user_by_discord_id_resolves_user():
    conn = _conn(fetchone=("u1", "a@b.com", "alice"))
    store = SessionStore(conn)
    user = store.get_user_by_discord_id("disc_999")
    assert user is not None
    assert user.user_id == "u1"
    assert user.discord_id == "disc_999"
