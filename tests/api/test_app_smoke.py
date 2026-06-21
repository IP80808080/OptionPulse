"""FastAPI application smoke test (P5.H5 / BUG-41).

`build_app()` wires the *real* production app — Authentik SSO routes, tier-gated
read endpoints, the SSE stream, `/healthz`, and a locked CORS allowlist — over
live Postgres / ClickHouse / Valkey backends. Nothing ever started it in CI, so
an import error or a broken router-wiring change could merge while every unit
test stayed green. This boots the assembled app in-process and asserts:

  * `GET /healthz`             → 200 (the app is up and serving)
  * `GET /api/v1/signals/live` → 401 (a tier-gated route rejects an unauthenticated
    request *before* touching any backend — proves the auth dependency is wired)

The gated-route 401 path is resolved by the combined auth dependency
(`make_get_current_user`) and short-circuits with no session + no `X-Api-Key`, so
it needs no DB schema — only that the app assembled and the dependency is mounted.

Runs only when the live wiring is configured (CI sets `SESSION_SECRET` + the
backend service env, see `.gitea/workflows/ci.yml::fastapi-smoke`). Locally,
`pytest tests/` skips it cleanly rather than requiring a Postgres/ClickHouse.
Secrets come from the environment (B-SEC-1); none are hardcoded here.
"""
from __future__ import annotations

import os

import pytest

# build_app() reads SESSION_SECRET (required, no default — B-SEC-1) and connects
# to live PG/CH. Absent that env we are running locally without backends: skip.
if not os.environ.get("SESSION_SECRET"):
    pytest.skip(
        "FastAPI smoke needs SESSION_SECRET + live PG/CH (CI fastapi-smoke job only)",
        allow_module_level=True,
    )

pytest.importorskip("fastapi")
pytest.importorskip("httpx")  # fastapi.testclient transport
pytest.importorskip("psycopg2")
pytest.importorskip("clickhouse_connect")

from fastapi.testclient import TestClient  # noqa: E402

from services.api.app import build_app  # noqa: E402


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(build_app())


def test_healthz_is_up(client: TestClient) -> None:
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_gated_signals_route_rejects_unauthenticated(client: TestClient) -> None:
    # No session cookie, no X-Api-Key → the tier gate must reject, not serve data
    # (B-CMP-3). 401 is the unauthenticated case; 403 would also be acceptable.
    resp = client.get("/api/v1/signals/live")
    assert resp.status_code in (401, 403), resp.text
