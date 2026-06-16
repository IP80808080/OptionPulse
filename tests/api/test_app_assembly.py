"""
FE1.1 — FastAPI app-assembly tests (fastapi).

`fastapi` is absent from the CI images, so the module is skipped there via the
module-level `pytest.importorskip` (it runs locally / in a venv with FastAPI). Covers:
`/healthz`, that injected routers are mounted, that CORS is locked to the explicit
allowlist, and that a wildcard / empty origin list fails closed (B-SEC-1).
"""
from __future__ import annotations

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import APIRouter  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from services.api.app import create_app, parse_origins  # noqa: E402

_ORIGIN = "https://dash.optionpulse.in"


def test_healthz_ok():
    client = TestClient(create_app([], cors_origins=[_ORIGIN]))
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_injected_router_is_mounted():
    r = APIRouter()

    @r.get("/ping")
    def ping():
        return {"pong": True}

    client = TestClient(create_app([r], cors_origins=[_ORIGIN]))
    assert client.get("/ping").json() == {"pong": True}


def test_cors_allows_listed_origin_only():
    client = TestClient(create_app([], cors_origins=[_ORIGIN]))
    allowed = client.get("/healthz", headers={"Origin": _ORIGIN})
    assert allowed.headers.get("access-control-allow-origin") == _ORIGIN
    blocked = client.get("/healthz", headers={"Origin": "https://evil.example"})
    assert blocked.headers.get("access-control-allow-origin") != "https://evil.example"


def test_wildcard_or_empty_origins_fail_closed():
    with pytest.raises(ValueError):
        create_app([], cors_origins=["*"])
    with pytest.raises(ValueError):
        create_app([], cors_origins=[])


def test_parse_origins_splits_csv():
    assert parse_origins("https://a.in, https://b.in ,") == ["https://a.in", "https://b.in"]
    assert parse_origins(None) == []
