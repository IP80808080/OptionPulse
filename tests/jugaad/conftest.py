"""Shared fixtures: sandbox the static + tokens dirs into tmp paths (test-gated).

jugaad reads the dir env vars on every call, so setting them is enough — no reload.
"""

from __future__ import annotations

import pytest


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    static = tmp_path / "secrets"
    tokens = tmp_path / "tokens"
    static.mkdir()
    tokens.mkdir()
    monkeypatch.setenv("OP_ENV", "test")
    monkeypatch.setenv("JUGAAD_SECRETS_DIR", str(static))
    monkeypatch.setenv("JUGAAD_TOKENS_DIR", str(tokens))
    monkeypatch.delenv("KITE_HEADLESS_LOGIN_ENABLED", raising=False)

    from services.jugaad import secrets as secrets_mod

    class Box:
        static_dir = static
        tokens_dir = tokens
        secrets = secrets_mod

        def put_static(self, name: str, value: str) -> None:
            (static / name).write_text(value)

    return Box()
