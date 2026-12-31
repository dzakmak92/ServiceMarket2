"""Employee logins: the one allow-list (services/staff_access), route by route.

Every mounted route is walked. A route without a session must be on PUBLIC
below; every other one goes through auth.get_current_user, and there an
employee reaches only what the list names. A route nobody listed is refused:
new routes are closed to employees until somebody decides otherwise.

No database. The same walk over HTTP, with real accounts: test_staff_db.py.
"""
import asyncio
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(ROOT / "backend"))

import auth  # noqa: E402
import index  # noqa: E402
from routes import _pro  # noqa: E402
from services import staff_access as A  # noqa: E402

APP = index._build_app()

# Routes that take no session: a secret in the address or body, a provider's
# signature, or nothing private to give.
PUBLIC_PREFIXES = ("/api/portal/{share_token}", "/api/pm/public/", "/api/site-open/", "/api/campaign-open/",
                   "/api/prospector-open/", "/api/prospector-chat/{bid}", "/api/privacy/removal-",
                   "/api/tax/public/", "/api/cron", "/api/webhook/")
PUBLIC = {
    "GET /api/health", "GET /api/auth/registration", "POST /api/auth/register", "POST /api/auth/login",
    "POST /api/auth/logout", "POST /api/auth/refresh", "POST /api/auth/forgot-password",
    "POST /api/auth/reset-password", "POST /api/auth/verify-email", "POST /api/auth/mfa/login",
    "POST /api/auth/staff-invite/check", "POST /api/auth/staff-invite/accept",
    "GET /api/calendar-feed/{token}.ics", "POST /api/client-errors", "GET /api/tax/expense-categories",
    "GET /api/me/purge-due", "POST /api/me/purge-due", "GET /api/recurring/top-up", "POST /api/recurring/top-up",
    "POST /api/privacy/data-rights-request",
}

# What no employee may reach, whatever somebody adds to the list later.
OWNER_ONLY = re.compile(
    r"^\w+ /api/(plan|billing|staff|tax|me|admin|owner|prospector|campaigns|outreach|calculator|feedback)\b"
    r"|^(PATCH|PUT|POST|DELETE) /api/(profile|calendar)\b|/invoice-number|/readiness$(?<!\{invoice_id\}/readiness)"
    r"|export\.(csv|zip)|/customers/import|/api/auth/(mfa|onboarding|handover)|/time-logs/\{log_id\}"
    # Article catalogues: search and list are the office's, the rest is not.
    r"|^(POST|PUT|PATCH|DELETE) /api/catalogs\b|/api/ai-quote/consent")


def _deps(d, out):
    for s in d.dependencies:
        out.add(s.call)
        _deps(s, out)
    return out


def _routes():
    from services import plan_guard
    for r in APP.routes:
        if getattr(r, "dependant", None) is None:
            continue
        calls = _deps(r.dependant, set()) - {plan_guard.gate}
        for m in sorted(r.methods):
            # require_admin asks get_current_user itself (auth.py).
            yield f"{m} {r.path}", m, r, bool(calls & {auth.get_current_user, auth.require_admin})


ROUTES = list(_routes())


def _admit(role, method, route):
    async def member(_uid):
        return {"id": "s", "pro_id": "p", "role": role, "name": "Ada"}
    real = A.member_of
    A.member_of = member
    try:
        user = {"id": "u", "role": "staff"}
        asyncio.run(A.admit(SimpleNamespace(scope={"route": route}, method=method, headers={}), user))
        return user
    finally:
        A.member_of = real


def _may(role, method, route):
    try:
        return bool(_admit(role, method, route)["staff"])
    except HTTPException as e:
        assert e.status_code == 403
        return False


def test_every_route_has_a_session_or_is_known_to_be_public():
    assert len(ROUTES) > 400
    unknown = [k for k, _, r, session in ROUTES
               if not session and k not in PUBLIC and not r.path.startswith(PUBLIC_PREFIXES)]
    assert not unknown, f"routes without a sign-in that nobody listed as public: {unknown}"


def test_walk_office_and_worker_reach_exactly_the_list():
    office = {k for k, m, r, s in ROUTES if s and _may("office", m, r)}
    worker = {k for k, m, r, s in ROUTES if s and _may("worker", m, r)}
    # The portal page is public; listed so an employee's look at it is known.
    assert office == A.OFFICE_ROUTES - {"GET /api/portal/{share_token}"}
    assert worker == A.WORKER_ROUTES
    assert worker < office
    refused = {k for k, _, _, s in ROUTES if s} - office
    assert len(refused) > 150


def test_no_listed_route_belongs_to_the_owner():
    assert [k for k in A.OFFICE_ROUTES if OWNER_ONLY.search(k)] == []
    # and the pattern does know them:
    for k in ("GET /api/plan", "POST /api/plan/request", "PATCH /api/profile/pro", "GET /api/tax/exports/datev.csv",
              "PUT /api/profile/pro/invoice-number", "GET /api/staff", "DELETE /api/me", "GET /api/me/export",
              "GET /api/invoices/export.zip", "GET /api/admin/users", "GET /api/customers/export.csv",
              "POST /api/catalogs", "DELETE /api/catalogs/{catalog_id}", "POST /api/ai-quote/consent",
              "PATCH /api/jobs/{job_id}/time-logs/{log_id}", "GET /api/tax/exports/bmd.zip"):
        assert OWNER_ONLY.search(k) and not A.allowed("office", *k.split(" ", 1)), k


def test_a_worker_has_the_own_work_and_the_own_account_only():
    for k in A.WORKER_ROUTES:
        path = k.split(" ", 1)[1]
        assert path.startswith(("/api/my-work", "/api/auth/")), k


def test_every_listed_route_exists():
    mounted = {k for k, *_ in ROUTES}
    assert A.OFFICE_ROUTES - mounted == set(), "a renamed route is refused; the list must follow"


def test_unknown_roles_paths_and_methods_are_refused():
    assert not A.allowed(None, "GET", "/api/jobs")
    assert not A.allowed("owner", "GET", "/api/jobs")
    assert not A.allowed("office", "GET", None)
    assert not A.allowed("office", "GET", "/api/jobs/")
    assert not A.allowed("office", "HEAD", "/api/jobs")
    assert A.allowed("office", "get", "/api/jobs")


def _client(role, user_role="staff"):
    """A new app with a route nobody listed, and the caller's row."""
    app = FastAPI()

    @app.get("/api/brand-new")
    async def brand_new(user: dict = Depends(auth.get_current_user)):
        return {"ok": True}

    @app.get("/api/jobs")
    async def jobs(user: dict = Depends(auth.get_current_user)):
        return {"pro_id": await _pro.require_pro_id(user)}

    return TestClient(app)


@pytest.fixture
def people(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "staff-access-local-only")
    rows = {"o": "office", "w": "worker", "x": None}

    async def load(uid):
        return {"id": uid, "email": f"{uid}@local.example.com", "role": "staff" if uid in rows else uid}, 0

    async def member(uid):
        return {"id": f"s-{uid}", "pro_id": "biz", "role": rows[uid]} if rows[uid] else None
    monkeypatch.setattr(auth, "load_user_and_version", load)
    monkeypatch.setattr(A, "member_of", member)

    def call(uid, path):
        c = _client(None)
        c.cookies.set("access_token", auth.create_access_token(uid, f"{uid}@local.example.com"))
        return c.get(path)
    return call


def test_a_new_route_is_closed_to_employees_and_open_to_the_owner(people):
    assert people("tradesperson", "/api/brand-new").status_code == 200
    assert people("o", "/api/brand-new").status_code == 403
    assert people("w", "/api/brand-new").status_code == 403


def test_office_acts_for_the_business_and_the_worker_does_not(people):
    r = people("o", "/api/jobs")
    assert r.status_code == 200 and r.json() == {"pro_id": "biz"}
    assert people("w", "/api/jobs").status_code == 403


def test_an_ended_access_is_signed_out(people):
    assert people("x", "/api/jobs").status_code == 401


def test_a_kind_of_account_nobody_knows_is_refused(people):
    assert people("customer", "/api/jobs").status_code == 403


def test_an_employee_is_never_an_admin(monkeypatch):
    monkeypatch.setattr(auth, "ADMIN_EMAILS", {"chef@local.example.com"})
    u = {"email": "chef@local.example.com", "is_email_verified": True}
    assert auth.is_admin({**u, "role": "tradesperson"})
    assert not auth.is_admin({**u, "role": "staff"})


def test_a_worker_has_no_business_even_past_the_list():
    for staff in (None, {"role": "worker", "pro_id": "biz"}, {"role": "office"}):
        with pytest.raises(HTTPException) as e:
            asyncio.run(_pro.require_pro_id({"id": "u", "role": "staff", "staff": staff}))
        assert e.value.status_code == 403
    office = {"id": "u", "role": "staff", "staff": {"role": "office", "pro_id": "biz"}}
    assert asyncio.run(_pro.require_pro_id(office)) == "biz"
    with pytest.raises(HTTPException):
        asyncio.run(_pro.require_owner_id(office))


def test_files_of_the_business_stay_with_the_owner():
    ok = A.office_may_open
    assert ok("job-photos", "biz/x.jpg") and ok("documents", "biz/job/x.pdf") and ok("logos", "biz/l.png")
    assert not ok("documents", "biz/gewerbeschein.pdf")
    assert not ok("receipts", "biz/beleg.pdf")
    assert not ok("logos", "biz/l.png", delete=True)
    assert not ok("exports", "biz/a/b.zip") and not ok("something-new", "biz/a/b")
