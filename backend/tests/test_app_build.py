"""The Vercel entry point builds, its schema builds, and production is locked
down. No database needed: lifespan never runs (TestClient without `with`).

Run with: python -m pytest -q backend/tests/test_app_build.py
"""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(ROOT / "backend"))

import index  # noqa: E402


def _build(monkeypatch, *, production: bool):
    monkeypatch.delenv("VERCEL_ENV", raising=False)
    if production:
        monkeypatch.setenv("ENVIRONMENT", "production")
    else:
        monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.setenv("FRONTEND_URL", "https://servicemarket.example")
    app = index._build_app()
    assert not isinstance(app, type(lambda: None)), "fell back to the boot-failure app"
    return app


def test_every_route_mounted_and_schema_builds(monkeypatch):
    app = _build(monkeypatch, production=False)
    schema = app.openapi()          # raised PydanticUserError (ForwardRef) before
    assert len(schema["paths"]) > 150
    # The placeholder Stripe webhook was removed (go-live wave 2): nothing
    # sent to it, and it answered 200 to anyone.
    assert "/api/webhook/stripe" not in schema["paths"]
    c = TestClient(app)
    assert c.get("/api/openapi.json").status_code == 200
    assert c.get("/api/docs").status_code == 200


def test_no_route_reads_request_as_a_query_parameter(monkeypatch):
    # Postponed annotations once made FastAPI take `request: Request` for a
    # query parameter (422 on every call). No operation in the schema may
    # carry one called `request`.
    schema = _build(monkeypatch, production=False).openapi()
    for path, ops in schema["paths"].items():
        for op in ops.values():
            names = [p.get("name") for p in op.get("parameters", [])]
            assert "request" not in names, path


@pytest.mark.parametrize("path", ["/api/docs", "/api/redoc", "/api/openapi.json"])
def test_docs_off_in_production(monkeypatch, path):
    c = TestClient(_build(monkeypatch, production=True))
    assert c.get(path).status_code == 404


def test_vercel_production_counts_as_production(monkeypatch):
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    c = TestClient(index._build_app())
    assert c.get("/api/openapi.json").status_code == 404


def _preflight(client, origin):
    return client.options("/api/health", headers={
        "Origin": origin, "Access-Control-Request-Method": "GET"})


def test_cors_production_has_no_localhost(monkeypatch):
    c = TestClient(_build(monkeypatch, production=True))
    r = _preflight(c, "http://localhost:3000")
    assert r.headers.get("access-control-allow-origin") is None
    r = _preflight(c, "https://servicemarket.example")
    assert r.headers.get("access-control-allow-origin") == "https://servicemarket.example"


def test_cors_production_ignores_a_localhost_frontend_url(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:3000")
    c = TestClient(index._build_app())
    assert _preflight(c, "http://localhost:3000").headers.get(
        "access-control-allow-origin") is None


def test_cors_development_allows_localhost(monkeypatch):
    c = TestClient(_build(monkeypatch, production=False))
    assert _preflight(c, "http://localhost:3000").headers.get(
        "access-control-allow-origin") == "http://localhost:3000"


def test_busy_pool_answers_503(monkeypatch):
    import asyncio

    from db import pg

    class Busy:
        async def acquire(self, timeout=None):
            raise asyncio.TimeoutError

    monkeypatch.setattr(pg, "_pool", Busy())
    c = TestClient(_build(monkeypatch, production=False))
    r = c.post("/api/auth/login", json={"email": "a@b.at", "password": "x"})
    assert r.status_code == 503, r.text
    assert r.headers.get("retry-after") == "2"
