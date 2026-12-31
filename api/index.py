"""Vercel serverless entry point.

Vercel discovers `app` in this module and serves it as an ASGI function.
Everything under /api/* routes here; the React build is served statically.

This mounts ONLY the Postgres routes. The MongoDB-backed modules are
deliberately excluded — there is no MongoDB on Vercel, so importing them
would fail at cold start. They stay in the repo until each is ported.

Everything lives in this one file on purpose. A second module beside it in
api/ — even underscore-prefixed, which Vercel's own convention says is not an
endpoint — made the platform stop matching the `functions` pattern in
vercel.json and reject the deployment before building. One file in api/ is the
arrangement Vercel accepts.

The application is built inside `_build_app()` so the call can be guarded. If
anything in it raises, `app` falls back to a bare ASGI callable written with
the standard library alone, which answers with the failing exception. Without
that, an import error means Vercel never receives an `app` object at all and
every request returns INTERNAL_FUNCTION_INVOCATION_FAILED with no module name
and no traceback — a failure that erases its own explanation.
"""
# No `from __future__ import annotations` here: the route functions below are
# defined inside _build_app() and annotated with names imported there
# (Request). Postponed annotations are strings resolved against module
# globals, where those names do not exist, so FastAPI took `request` for a
# query parameter: a route taking `request` answered 422 and /api/openapi.json 500.
import json
import logging
import os
import re
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _scrub(text: str) -> str:
    """Strip credentials out of anything derived from the connection string.

    Diagnostics get returned over HTTP, and a DSN carries the database
    password. Never let one reach a response body or a log line.
    """
    return re.sub(r"://[^@\s/]+@", "://***@", text)


# The modules no route may be served without: authentication, the database
# layer, the plan gate every router is mounted behind, and the ownership
# check's 404. If one fails to import, nothing is mounted (see _build_app).
# The admin's two-factor login and the admin audit trail (migration 106)
# are part of authentication: without them an admin with two-factor could
# not sign in, and admin routes would change things unrecorded.
CORE_MODULES: tuple[str, ...] = (
    "db.pg",
    "auth",
    "routes._pro",
    "routes.auth_routes",
    "routes.mfa_routes",
    "services.admin_audit",
    "services.admin_mfa",
    "repositories.ownership",
    "services.plan_guard",
    "services.staff_access",
)

# Every router, as (module, attribute), in mount order. Order matters where
# paths overlap: lead_routes before job_routes, or job_routes' GET
# /jobs/{job_id} would take /jobs/leads. A module that fails to import is
# skipped with all its routers; the others are mounted.
ROUTER_SPECS: tuple[tuple[str, str], ...] = (
    ("routes.admin_routes", "router"),
    ("routes.auth_routes", "router"),
    ("routes.staff_routes", "public_router"),     # accepting an invitation
    ("routes.staff_routes", "router"),            # Mitarbeiter (owner)
    ("routes.staff_routes", "assignments_router"),  # who is on which job
    ("routes.my_work_routes", "router"),          # an employee's own work
    ("routes.customer_io_routes", "router"),      # CSV import/export, before
    ("routes.mfa_routes", "router"),              # admin two-factor (core)
    ("routes.customer_routes", "router"),         # /customers/{customer_id}
    ("routes.lead_routes", "router"),             # Anfragen inbox
    ("routes.job_routes", "router"),
    ("routes.quote_routes", "router"),
    ("routes.profile_routes", "router"),
    ("routes.recurring_routes", "router"),
    ("routes.template_routes", "router"),
    ("routes.catalog_routes", "router"),
    ("routes.estimate_routes", "router"),
    ("routes.privacy_pg_routes", "router"),
    ("routes.privacy_pg_routes", "me_router"),
    ("routes.quote_routes", "invoice_router"),
    ("routes.invoice_routes", "router"),
    ("routes.tax_pg_routes", "router"),
    ("routes.books_routes", "router"),            # period locks, expense history, accountant ZIP
    ("routes.pm_pg_routes", "router"),
    ("routes.pm_pg_routes", "timer_router"),
    ("routes.pm_template_routes", "router"),
    ("routes.pm_template_routes", "job_router"),
    ("routes.upload_routes", "router"),
    ("routes.weather_routes", "router"),
    ("routes.quote_routes", "public_router"),     # customer portal
    ("routes.pm_pg_routes", "portal_router"),
    ("routes.pm_template_routes", "public_router"),
    ("routes.tax_pg_routes", "public_router"),
    ("routes.upload_routes", "portal_router"),
    ("routes.prospector_routes", "router"),
    ("routes.prospector_chat_routes", "router"),
    ("routes.prospector_routes", "public_router"),
    ("routes.feedback_routes", "router"),
    ("routes.feedback_routes", "admin_router"),
    ("routes.notification_routes", "router"),
    ("routes.calc_routes", "router"),             # Wave E P01
    ("routes.ai_quote_routes", "router"),         # quote draft from text and photos
    ("routes.owner_catalog_routes", "router"),
    ("routes.customer_site_routes", "router"),    # Websites (owner)
    ("routes.calculator_routes", "router"),       # Anfragen-Rechner
    ("routes.site_open_routes", "router"),        # public widget API
    ("routes.campaign_routes", "router"),
    ("routes.campaign_routes", "public_router"),
    ("routes.outreach_routes", "router"),        # outreach hardening (owner)
    ("routes.outreach_routes", "public_router"), # e-mail consent confirmation link
    ("routes.plan_routes", "router"),
    ("routes.plan_routes", "admin_router"),
    ("routes.abo_routes", "router"),
    ("routes.abo_routes", "admin_router"),
    ("routes.cron_routes", "router"),             # scheduled jobs, one each
    ("routes.followup_routes", "router"),         # review requests, visits to schedule
    ("routes.document_mail_routes", "router"),    # documents sent by the platform
    ("routes.document_mail_routes", "webhook_router"),  # provider events (signed)
    ("routes.invoice_number_routes", "router"),   # format of new invoice numbers
    ("routes.calendar_routes", "router"),         # holidays, feed settings
    ("routes.calendar_routes", "public_router"),  # the ICS feed (secret token)
    ("routes.error_routes", "public_router"),     # POST /client-errors (public)
    ("routes.error_routes", "admin_router"),      # admin "Fehler" section
    ("routes.audit_routes", "router"),            # admin Protokoll (audit trail)
    ("routes.setup_routes", "router"),            # admin Einrichtung (settings, job runs)
)


async def _capture(scope, *, exc=None, status=500) -> None:
    """Hand a failed request to services/error_log. Never raises."""
    try:
        from services import error_log
        await error_log.capture_request(scope, exc=exc, status=status)
    except Exception as e:  # noqa: BLE001 — recording must never fail a request
        logger.warning("error capture unavailable: %s", type(e).__name__)


def _secret_ok(headers) -> bool:
    """The cron secret (PURGE_SECRET) opens the full /api/health, for the
    operator, even when auth itself failed to import. Standard library only."""
    import hmac
    secret = os.environ.get("PURGE_SECRET")
    if not secret:
        return False
    supplied = (headers.get("x-purge-secret")
                or (headers.get("authorization") or "").removeprefix("Bearer ").strip())
    return bool(supplied) and hmac.compare_digest(
        supplied.encode("utf-8", "surrogatepass"), secret.encode("utf-8", "surrogatepass"))


async def _health_admin(request) -> bool:
    """An admin session, or the cron secret. Never raises."""
    try:
        if _secret_ok(request.headers):
            return True
        import asyncio
        from auth import get_current_user_optional, is_admin
        user = await asyncio.wait_for(get_current_user_optional(request), timeout=3.0)
        return is_admin(user)
    except Exception:  # noqa: BLE001 — no database, no auth: not an admin
        return False


def _build_app():
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware

    # Production is ENVIRONMENT=production, or Vercel's own production marker
    # (the same test auth._is_production makes for cookies).
    production = (os.environ.get("VERCEL_ENV") == "production"
                  or os.environ.get("ENVIRONMENT", "").lower() in ("production", "prod"))

    # The interactive docs and the schema are a map of every route and field
    # for anyone who asks; in production nobody needs them, so they are off.
    app = FastAPI(title="ServiceMarket API", version="2.0.0",
                  docs_url=None if production else "/api/docs",
                  redoc_url=None if production else "/api/redoc",
                  openapi_url=None if production else "/api/openapi.json")

    # In production the API is same-origin with the SPA, so CORS only matters
    # for local development against a separately-served frontend. A localhost
    # origin with credentials in production would let any page served on a
    # visitor's own machine call the API with their session.
    origins = [o for o in (
        os.environ.get("FRONTEND_URL"),
        *(() if production else ("http://localhost:3000", "http://localhost:3001")),
    ) if o and not (production and ("localhost" in o or "127.0.0.1" in o))]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])

    # The Anfragen-Rechner's public routes set their own CORS header for the
    # business's websites and never read a session. Starlette's middleware
    # adds `Allow-Credentials: true` to every response that had an Origin;
    # on these routes it is taken off again. Added after CORSMiddleware, so
    # it wraps it and sees its headers.
    class _NoCredentialsOnSiteOpen:
        def __init__(self, inner):
            self.inner = inner

        async def __call__(self, scope, receive, send):
            if scope.get("type") != "http" or not scope.get("path", "").startswith("/api/site-open/"):
                return await self.inner(scope, receive, send)

            async def strip(message):
                if message.get("type") == "http.response.start":
                    message = {**message, "headers": [
                        (k, v) for k, v in message.get("headers", [])
                        if k.lower() != b"access-control-allow-credentials"]}
                await send(message)
            return await self.inner(scope, receive, strip)

    app.add_middleware(_NoCredentialsOnSiteOpen)

    # Own error tracking (services/error_log.py, migration 104): an
    # unhandled exception or a 5xx answer is recorded, grouped by
    # fingerprint, scrubbed. Added last, so it wraps every other middleware
    # and sees the status the client gets. The response is never changed:
    # an exception is re-raised for Starlette's own 500, and the recorder
    # never raises and gives up within a few seconds, so a database that is
    # down cannot turn a 500 into a hang.
    class _ErrorCapture:
        def __init__(self, inner):
            self.inner = inner

        async def __call__(self, scope, receive, send):
            if scope.get("type") != "http":
                return await self.inner(scope, receive, send)
            seen = {"status": 0}

            async def watch(message):
                if message.get("type") == "http.response.start":
                    seen["status"] = int(message.get("status") or 0)
                await send(message)
            try:
                await self.inner(scope, receive, watch)
            except Exception as exc:
                await _capture(scope, exc=exc, status=500)
                raise
            if seen["status"] >= 500:
                await _capture(scope, status=seen["status"])

    app.add_middleware(_ErrorCapture)

    # Route imports are guarded in two tiers. The core (CORE_MODULES: auth,
    # the database layer, the plan gate, the ownership 404) fails hard as it
    # always did: nothing is mounted and /api/health names the error, since
    # routes without their auth or their plan gate must never be served.
    # Every other router module is imported on its own: one that fails is
    # logged with its name and traceback and left out, the rest of the API
    # stays up, and /api/health lists it under `failed_routers` and reports
    # "degraded". Before, one broken module removed the whole API.
    import_error: str | None = None
    failed_routers: list[str] = []
    try:
        import importlib
        from fastapi import Depends
        from fastapi.responses import JSONResponse

        loaded = {name: importlib.import_module(name) for name in CORE_MODULES}
        plan_guard = loaded["services.plan_guard"]

        routers: dict[tuple[str, str], object] = {}
        for module_name, attr in ROUTER_SPECS:
            if module_name in failed_routers:
                continue
            try:
                mod = loaded.get(module_name) or importlib.import_module(module_name)
                loaded[module_name] = mod
                routers[(module_name, attr)] = getattr(mod, attr)
            except Exception:  # noqa: BLE001 — one router, reported below
                # A core module (auth's own router) is never skipped softly:
                # without it the API must not be served at all.
                if module_name in CORE_MODULES:
                    raise
                failed_routers.append(module_name)
                logger.error("router module %s failed to import; its routes are NOT "
                             "mounted, the rest of the API is\n%s",
                             module_name, traceback.format_exc())

        # In ROUTER_SPECS order (lead before job, see there). The plan gate
        # (services/plan_guard.gate) runs before every route: once the trial
        # or plan ended without a plan, a mutating tenant call is refused
        # unless services/plans.NEVER_LIMITED names it. One check for all
        # routes, so a new route cannot slip past it (tests/test_plans_db.py
        # walks every route).
        for module_name, attr in ROUTER_SPECS:
            if module_name in failed_routers:
                continue
            app.include_router(routers[(module_name, attr)], prefix="/api",
                               dependencies=[Depends(plan_guard.gate)])

        NotOwned = loaded["repositories.ownership"].NotOwned

        # An id from another business is answered like a missing one, wherever
        # the check fires. Routes that already catch LookupError keep doing
        # so; this covers the ones that never expected a lookup to fail.
        @app.exception_handler(NotOwned)
        async def _not_owned(_request: Request, exc: NotOwned):
            return JSONResponse({"detail": str(exc) or "Not found"}, status_code=404)

        # A create the plan does not allow, or any change once the trial
        # ended without a plan: 402 with the reason at the top level
        # ({code: plan_limit | plan_feature | plan_required, section, limit,
        # used, detail}), so the app can show its paywall dialog.
        @app.exception_handler(plan_guard.PlanRefused)
        async def _plan_refused(_request: Request, exc: plan_guard.PlanRefused):
            return JSONResponse(exc.refusal.body(), status_code=402)

        PoolTimeout = loaded["db.pg"].PoolTimeout

        # Every connection on this instance is busy: say so and let the
        # client retry, rather than holding the request open.
        @app.exception_handler(PoolTimeout)
        async def _pool_timeout(_request: Request, exc: PoolTimeout):
            logger.error("database pool exhausted: %s", exc)
            return JSONResponse({"detail": "The service is busy. Please try again."},
                                status_code=503, headers={"Retry-After": "2"})

        # A write into a closed bookkeeping period (migration 108): 409 with
        # {code: period_locked, detail, period}. The repositories ask first
        # (repositories.books.PeriodLocked); the database trigger is the
        # backstop for every other path and raises SQLSTATE SMLCK with the
        # same German sentence.
        try:
            books = importlib.import_module("repositories.books")
            from asyncpg.exceptions import UnknownPostgresError

            @app.exception_handler(books.PeriodLocked)
            async def _period_locked(_request: Request, exc):
                return JSONResponse(exc.body(), status_code=409)

            @app.exception_handler(UnknownPostgresError)
            async def _unknown_pg(_request: Request, exc: UnknownPostgresError):
                if getattr(exc, "sqlstate", None) == books.LOCK_SQLSTATE:
                    return JSONResponse({"code": "period_locked",
                                         "detail": getattr(exc, "message", None) or str(exc),
                                         "period": None}, status_code=409)
                raise exc
        except Exception:  # noqa: BLE001 - the routes still answer, as a 500
            logger.error("period-lock handlers not installed\n%s", traceback.format_exc())
    except Exception as exc:  # noqa: BLE001 — must not propagate
        import_error = f"{type(exc).__name__}: {exc}"
        logger.error("core route import failed — API routes are NOT mounted\n%s",
                     traceback.format_exc())

    @app.on_event("startup")
    async def startup() -> None:
        """Serverless startup: open a small pool and nothing else.

        No index creation, no seeding, no background tasks — this runs on
        every cold start, and a serverless function is killed as soon as the
        response is sent, so a background asyncio task would never finish.
        Scheduled work belongs in Vercel Cron or pg_cron.

        A failure here is logged, never raised. Raising in a startup handler
        aborts ASGI lifespan, which takes down every route — including
        /api/health, the one endpoint whose purpose is to report that the
        database is misconfigured. The pool opens lazily on first query
        instead, so the app boots without a database and says so.
        """
        try:
            # Imported inside the guard: if backend/ is missing from the
            # bundle this raises ModuleNotFoundError, and an unguarded import
            # would abort lifespan as surely as a failed connection.
            from db.pg import init_pool, serverless_pool_size
            # A few connections per instance, none idle (DB_POOL_MIN/MAX,
            # default 0/3). Vercel may run many instances concurrently, and
            # each holding ten would exhaust the pooler.
            lo, hi = serverless_pool_size()
            await init_pool(min_size=lo, max_size=hi)
        except Exception as exc:  # noqa: BLE001 — must not propagate
            logger.error("startup: Postgres pool unavailable: %s", _scrub(str(exc)))

    @app.on_event("shutdown")
    async def shutdown() -> None:
        try:
            from db.pg import close_pool
            await close_pool()
        except Exception as exc:  # noqa: BLE001 — teardown must not 500
            logger.warning("shutdown: %s", _scrub(str(exc)))

    @app.get("/api/health")
    async def health(request: Request):
        """Public: status, database and how many router modules failed to
        import. Everything else (route count, region, version, release,
        whether DATABASE_URL is set, the failed modules' names, the
        database error and the DSN breakdown, a core import error) only for
        an admin session or the cron secret (_health_admin)."""
        detail = None
        try:
            from db.pg import fetchval
            await fetchval("select 1")
            db_ok = True
        except Exception as exc:
            db_ok = False
            detail = _scrub(f"{type(exc).__name__}: {exc}")
            logger.error("health: database unreachable: %s", detail)
        degraded = (not db_ok) or bool(import_error) or bool(failed_routers)
        public = {
            "status": "degraded" if degraded else "ok",
            "database": "connected" if db_ok else "unavailable",
            "failed_router_count": len(failed_routers),
        }
        if not await _health_admin(request):
            return public
        body = {
            **public,
            "database_url_set": bool(os.environ.get("DATABASE_URL")),
            "routes_mounted": len(app.routes),
            "version": "2.0.0",
            "region": os.environ.get("VERCEL_REGION"),
            "release": (os.environ.get("VERCEL_GIT_COMMIT_SHA") or "")[:12] or None,
        }
        if detail:
            body["detail"] = detail
            # Show what the connection string actually contains when it fails.
            # Supabase's pooler reports the underlying role in its error
            # regardless of the tenant sent, so "user postgres" alone cannot
            # distinguish a missing project ref from a wrong password. Never
            # includes the password itself.
            dsn = os.environ.get("DATABASE_URL")
            if dsn:
                from urllib.parse import urlsplit
                try:
                    u = urlsplit(dsn)
                    pw = u.password or ""
                    body["dsn"] = {
                        "user": u.username,
                        "host": u.hostname,
                        "port": u.port,
                        "database": (u.path or "").lstrip("/"),
                        "password_present": bool(pw),
                        "password_is_placeholder":
                            pw.lower().replace("-", "") in ("yourpassword", "password"),
                        "password_needs_encoding":
                            any(c in pw for c in "@:/?#[]"),
                    }
                except Exception as exc:  # noqa: BLE001 — reporting only
                    body["dsn"] = {"parse_error": f"{type(exc).__name__}: {exc}"[:160]}
        if import_error:
            body["import_error"] = _scrub(import_error)
        # Module names only: what is missing, not why (the why, with its
        # traceback, is in the function log).
        body["failed_routers"] = list(failed_routers)
        return body

    return app


def _build_fallback(exc: BaseException):
    """A bare ASGI app that reports why the real one could not be built.

    Standard library only, by design — it has to work in the case where
    fastapi itself is what failed to import.
    """
    body = json.dumps({
        "status": "boot_failed",
        "error": f"{type(exc).__name__}: {exc}",
        "python": sys.version.split()[0],
        "bundle": sorted(p.name for p in Path(__file__).resolve().parent.parent.iterdir()),
        "hint": "The function started but the application failed to build. A "
                "ModuleNotFoundError for a third-party package means pip did not "
                "install api/requirements.txt; one for 'routes' or 'db' means "
                "backend/ is missing from the function bundle.",
    }, indent=2).encode()

    async def fallback(scope, receive, send):
        if scope.get("type") == "lifespan":
            # Answer the protocol properly; an unanswered lifespan message
            # leaves some servers waiting rather than serving.
            while True:
                message = await receive()
                if message["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif message["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        if scope.get("type") != "http":
            return
        await send({
            "type": "http.response.start",
            "status": 500,
            "headers": [(b"content-type", b"application/json"),
                        (b"cache-control", b"no-store")],
        })
        await send({"type": "http.response.body", "body": body})

    return fallback


try:
    _resolved = _build_app()
except Exception as _exc:  # noqa: BLE001 — must never propagate
    logger.error("FATAL: the application could not be built\n%s", traceback.format_exc())
    _resolved = _build_fallback(_exc)

# Bound at module level, unindented, unconditionally. Vercel's Python builder
# scans the file for a top-level `app` (or `handler`) symbol to decide it is a
# Serverless Function at all. Assigning it inside the try above hid it from
# that scan, and the deployment was rejected before building with "The pattern
# api/index.py defined in `functions` doesn't match any Serverless Functions
# inside the `api` directory" — an error about discovery, not about the code.
app = _resolved
