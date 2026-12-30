"""One broken router module no longer takes the whole API down.

api/index.py imports every router module on its own: a module that fails is
logged with its name, left out, and listed in /api/health (which then says
"degraded"; the names for an admin or the cron secret, the count for
everyone); everything else is mounted. The core (auth, the database
layer, the plan gate, the ownership check) still fails hard: nothing is
mounted, as before.

No database: lifespan never runs (TestClient without `with`).
Run with: python -m pytest -q backend/tests/test_router_guard.py
"""
import logging
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(ROOT / "backend"))

import index  # noqa: E402


def _paths(app):
    return {getattr(r, "path", "") for r in app.routes}


SECRET = "router-guard-local-secret"


@pytest.fixture(autouse=True)
def _operator_secret(monkeypatch):
    """The full /api/health is for an admin or the cron secret (W2-ERRORS);
    these tests read it with the secret."""
    monkeypatch.setenv("PURGE_SECRET", SECRET)


def _health(app):
    r = TestClient(app).get("/api/health", headers={"Authorization": f"Bearer {SECRET}"})
    assert r.status_code == 200, r.text
    body = r.json()
    # The public answer is the count alone, and says the same.
    pub = TestClient(app).get("/api/health").json()
    assert pub["failed_router_count"] == len(body["failed_routers"])
    assert pub["status"] == body["status"]
    assert set(pub) == {"status", "database", "failed_router_count"}, pub
    return body


def test_every_router_mounts_and_health_lists_no_failure():
    app = index._build_app()
    paths = _paths(app)
    assert "/api/weather" in paths or any(p.startswith("/api/weather") for p in paths)
    assert "/api/cron/{job}" in paths
    assert _health(app)["failed_routers"] == []


def test_every_spec_names_a_real_router():
    import importlib
    for module_name, attr in index.ROUTER_SPECS:
        mod = importlib.import_module(module_name)
        assert hasattr(getattr(mod, attr), "routes"), (module_name, attr)
    # The core is mounted from the same list where it has routes.
    assert ("routes.auth_routes", "router") in index.ROUTER_SPECS


def test_a_module_that_cannot_be_imported_is_skipped(monkeypatch, caplog):
    whole = _paths(index._build_app())
    # None in sys.modules makes `import routes.weather_routes` raise.
    monkeypatch.setitem(sys.modules, "routes.weather_routes", None)
    caplog.set_level(logging.ERROR)
    app = index._build_app()
    paths = _paths(app)
    weather = {p for p in whole if p.startswith("/api/weather")}
    assert weather and not (weather & paths), "the broken module's routes are gone"
    assert whole - weather <= paths, "every other route is still mounted"
    assert "/api/auth/login" in paths and "/api/customers" in paths
    body = _health(app)
    assert body["status"] == "degraded"
    assert body["failed_routers"] == ["routes.weather_routes"]
    assert "import_error" not in body, "a router failure is not a core failure"
    assert "routes.weather_routes" in caplog.text, "logged with the module name"


def test_a_module_that_raises_at_import_is_skipped(monkeypatch, tmp_path, caplog):
    (tmp_path / "w2o_broken_router.py").write_text(
        "from fastapi import APIRouter\n"
        "router = APIRouter(prefix='/w2o-broken')\n"
        "@router.get('')\n"
        "async def x():\n"
        "    return {}\n"
        "raise RuntimeError('half-finished deploy')\n")
    (tmp_path / "w2o_fine_router.py").write_text(
        "from fastapi import APIRouter\n"
        "router = APIRouter(prefix='/w2o-fine')\n"
        "@router.get('')\n"
        "async def x():\n"
        "    return {'fine': True}\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(index, "ROUTER_SPECS", index.ROUTER_SPECS + (
        ("w2o_broken_router", "router"), ("w2o_fine_router", "router")))
    caplog.set_level(logging.ERROR)
    app = index._build_app()
    paths = _paths(app)
    assert "/api/w2o-broken" not in paths
    assert "/api/w2o-fine" in paths, "a router listed after the broken one still mounts"
    c = TestClient(app)
    assert c.get("/api/w2o-fine").json() == {"fine": True}
    body = _health(app)
    assert body["status"] == "degraded" and body["failed_routers"] == ["w2o_broken_router"]
    # The list names modules only; the error itself stays in the log.
    assert "half-finished" not in str(body)
    assert "w2o_broken_router" in caplog.text and "half-finished deploy" in caplog.text


def test_a_router_attribute_that_is_missing_counts_as_a_failure(monkeypatch):
    monkeypatch.setattr(index, "ROUTER_SPECS", index.ROUTER_SPECS + (
        ("routes.weather_routes", "no_such_router"),))
    app = index._build_app()
    body = _health(app)
    assert body["failed_routers"] == ["routes.weather_routes"]
    assert not any(p.startswith("/api/weather") for p in _paths(app)), \
        "a module with a broken router is left out whole"


@pytest.mark.parametrize("core", ["routes.auth_routes", "auth", "db.pg", "services.plan_guard"])
def test_a_broken_core_module_still_fails_hard(monkeypatch, caplog, core):
    monkeypatch.setitem(sys.modules, core, None)
    caplog.set_level(logging.ERROR)
    app = index._build_app()
    api = {p for p in _paths(app) if p.startswith("/api/")}
    # Only the routes defined in index.py itself remain.
    assert api <= {"/api/health", "/api/webhook/stripe", "/api/docs", "/api/redoc",
                   "/api/openapi.json", "/api/docs/oauth2-redirect"}, api
    body = _health(app)
    assert body["status"] == "degraded" and body["import_error"]
    assert "core route import failed" in caplog.text


def test_a_core_router_without_its_attribute_fails_hard(monkeypatch, caplog):
    """routes.auth_routes is core and also in ROUTER_SPECS: a missing router
    attribute there (a rename, say) must not be skipped like any other
    router, leaving the API up without login."""
    import routes.auth_routes as auth_routes
    monkeypatch.delattr(auth_routes, "router")
    caplog.set_level(logging.ERROR)
    app = index._build_app()
    api = {p for p in _paths(app) if p.startswith("/api/")}
    assert "/api/customers" not in api and "/api/auth/login" not in api, "nothing is mounted"
    body = _health(app)
    assert body["status"] == "degraded" and "router" in body["import_error"]
    assert body["failed_routers"] == [], "not reported as a skipped router"
    assert "core route import failed" in caplog.text
