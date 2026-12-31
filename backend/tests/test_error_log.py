"""Own error tracking without a database (W2-ERRORS).

The scrubber, fingerprints and frames, the per-fingerprint throttle, the
recorder that never raises (and never hangs on a broken database), the
capture around every request in api/index.py, the public client-errors
endpoint's limits, the error_digest text, the declined-enquiry period and
the public /api/health shape. The database half (writes, reopen, admin
only, the digest mail once per fingerprint, retention, revoked functions)
is test_error_log_db.py.

Run with: python -m pytest -q backend/tests/test_error_log.py
"""
import asyncio
import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(ROOT / "backend"))

import index  # noqa: E402
from routes import error_routes  # noqa: E402
from services import error_log as E  # noqa: E402
from services import retention  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh():
    E.reset_state()
    error_routes.reset_limits()
    yield
    E.reset_state()
    error_routes.reset_limits()


# ── scrubbing ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw, gone, kept", [
    ("user max.muster@example.com not found", "max.muster@example.com", "<email>"),
    ("call +43 664 1234567 now", "1234567", "<phone>"),
    ("Tel. 0664/123 45 67", "123 45 67", "<phone>"),
    ("IBAN AT61 1904 3002 3457 3201 rejected", "3457", "<iban>"),
    ("iban=AT611904300234573201", "AT611904300234573201", "<"),
    ("GET /api/reset?token=abc123&email=x@y.at failed", "abc123", "?<query>"),
    ("from 203.0.113.7 refused", "203.0.113.7", "<ip>"),
    ("Authorization: Bearer abcdefghijklmnop.qrstuvwx", "abcdefghijklmnop", "<"),
    ("jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJl bad", "eyJhbGciOiJIUzI1NiJ9", "<token>"),
    ("password=hunter22 rejected", "hunter22", "<redacted>"),
    ("connect postgresql://app:s3cretpw@db.example:5432/x", "s3cretpw", "://***@"),
    ("reset link 9f8e7d6c5b4a39281706f5e4d3c2b1a0ffeeddcc expired", "9f8e7d6c5b4a3928", "<token>"),
    ("open /reset#k=abcdef", "abcdef", "#<fragment>"),
])
def test_scrub_removes_personal_data_and_secrets(raw, gone, kept):
    out = E.scrub(raw)
    assert gone not in out, out
    assert kept in out, out


@pytest.mark.parametrize("raw, gone", [
    # Query strings go whole, also after a secret or a JWT in them.
    ("https://x.at/p?token=abc&name=Max+Mustermann&address=Ring+1", "Mustermann"),
    ("https://x.at/p?token=abc&name=Max+Mustermann&address=Ring+1", "Ring"),
    ("GET /api/customers?search=Max%20Mustermann&session=abc&city=Wien 500", "Wien"),
    ("GET /api/customers?search=Max%20Mustermann&session=abc&city=Wien 500", "Mustermann"),
    ("/p?jwt=eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJl&name=Max", "name=Max"),
    # Secrets under compound or quoted keys, quoted values whole.
    ("{'password': 'hunter2'}", "hunter2"),
    ('{"password": "two words"}', "two words"),
    ("new_password=hunter2", "hunter2"),
    ("client_secret=abc123", "abc123"),
    ("smtp_password=geheim1", "geheim1"),
    ("refresh_token=abcdef123456", "abcdef123456"),
    ("PURGE_SECRET=abcd1234", "abcd1234"),
    ("JWT_SECRET: topsecret", "topsecret"),
    ("RESEND_API_KEY=re_12345678_abcdefgh", "re_12345678"),
    ("Passwort=geheim", "geheim"),
    ("Kennwort: 'geheim 2'", "geheim"),
    # Lower-case IBANs.
    ("iban at611904300234573201", "at611904300234573201"),
    ("iban at61 1904 3002 3457 3201", "3457"),
    # A database echoing the value that did not fit.
    ('invalid input syntax for type uuid: "Hans Huber, Hauptstrasse 5, 1010 Wien"', "Huber"),
    ("invalid input for query argument $1: 'Hans Huber' (invalid UUID 'Hans Huber': length must "
     "be between 32..36 characters, got 10)", "Huber"),
])
def test_scrub_closes_the_reviewed_gaps(raw, gone):
    out = E.scrub(raw)
    assert gone not in out, out
    assert "<" in out, out


def test_scrub_leaves_ordinary_text_and_frames_alone():
    for keep in ("Why? Because", "backend/routes/auth_routes.py:55 in reset_password",
                 "KeyError: 'password'", "TokenExpired in verify_token"):
        assert E.scrub(keep) == keep


def test_scrub_keeps_what_debugging_needs():
    msg = ("invalid input syntax for type uuid: 'abc' at 2026-12-30 10:15:00 "
           "job 3f2b8a5e-1c4d-4e6f-9a0b-1c2d3e4f5a6b line 123")
    out = E.scrub(msg)
    assert "2026-12-30" in out and "3f2b8a5e-1c4d-4e6f-9a0b-1c2d3e4f5a6b" in out and "line 123" in out


def test_scrub_caps_length_and_strips_control_characters():
    assert len(E.scrub("x" * 5000)) == E.MAX_MESSAGE
    assert len(E.scrub("y" * 5000, 40)) == 40
    assert "\x07" not in E.scrub("a\x07b")
    assert E.scrub(None) == ""


def test_scrub_drops_machine_paths():
    out = E.scrub("File /srv/someone/app/backend/routes/x.py, line 3")
    assert "/srv/" not in out and "backend/routes/x.py" in out


def test_routes_are_templates():
    assert E.normalise_route("/api/jobs/3f2b8a5e-1c4d-4e6f-9a0b-1c2d3e4f5a6b/decline?x=1") \
        == "/api/jobs/{id}/decline"
    assert E.normalise_route("/api/invoices/42") == "/api/invoices/{n}"
    assert E.normalise_route("/reset/abcDEF1234567890xyz") == "/reset/{token}"
    assert E.normalise_route("/kunde/max@example.com") == "/kunde/{x}"
    assert E.normalise_route("https://servicemarket.at/jobs/7#top") == "/jobs/{n}"
    assert E.normalise_route("/api/jobs/{job_id}") == "/api/jobs/{job_id}"
    assert E.normalise_route("") == "/"


def test_backend_frames_and_fingerprint():
    def inner():
        raise ValueError("bad value for max@example.com")
    try:
        inner()
    except ValueError as exc:
        frames, top = E.backend_frames(exc)
        scope = {"method": "POST", "path": "/api/jobs/123/x", "route": None}
        ev = E.backend_event(scope, exc=exc, status=500, role="tradesperson")
    assert top.endswith("in inner") and top.startswith("backend/tests/test_error_log.py")
    assert all(not f.startswith("/") and ":" in f for f in frames)
    assert ev["exc_type"] == "ValueError" and ev["route"] == "/api/jobs/{n}/x"
    assert "<email>" in ev["message"] and ev["status"] == 500 and ev["method"] == "POST"
    assert ev["role"] == "tradesperson" and len(ev["fingerprint"]) == 40
    # Same type, route and top frame: same group, whatever the message.
    again = E.make_event(source="backend", exc_type="ValueError", message="other",
                         route="/api/jobs/99/x", top_frame=top)
    assert again["fingerprint"] == ev["fingerprint"]
    other = E.make_event(source="frontend", exc_type="ValueError", message="other",
                         route="/api/jobs/99/x", top_frame=top)
    assert other["fingerprint"] != ev["fingerprint"]


def test_a_5xx_without_exception_is_grouped_by_status_and_route():
    class R:
        path = "/api/cron/{job}"
    class S:
        path = "/api/w/{x}"
    ev = E.backend_event({"method": "GET", "path": "/api/w/7", "route": S()}, status=503)
    assert ev["exc_type"] == "HTTP 503" and ev["route"] == "/api/w/{x}" and ev["top_frame"] is None
    # A scheduled job is its own group, by its name (a closed set); a name
    # that is not a job stays the template.
    ev = E.backend_event({"method": "GET", "path": "/api/cron/erasure", "route": R()}, status=500)
    assert ev["route"] == "/api/cron/erasure"
    other = E.backend_event({"method": "GET", "path": "/api/cron/price_index", "route": R()}, status=500)
    assert other["fingerprint"] != ev["fingerprint"]
    junk = E.backend_event({"method": "GET", "path": "/api/cron/kunde@example.com", "route": R()}, status=500)
    assert junk["route"] == "/api/cron/{job}"


def test_frontend_frames_drop_origin_query_and_hash():
    stack = ("TypeError: x is undefined\n"
             "    at renderRow (https://servicemarket.at/static/js/main.1a2b3c4d.js?v=9:2:3456)\n"
             "    at https://servicemarket.at/static/js/812.abcdef12.chunk.js:1:99\n")
    frames, top = E.frontend_frames(stack)
    assert frames[0] == "renderRow (static/js/main.1a2b3c4d.js:2:3456)"
    assert top == "static/js/main.js in renderRow"
    gecko = "renderRow@https://servicemarket.at/static/js/main.99ffee00.js:2:10\n"
    assert E.frontend_frames(gecko)[1] == top, "the same function in another build and browser"
    assert E.frontend_frames(None) == ([], None)


def test_release_from_the_commit(monkeypatch):
    monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "0123456789abcdef0123")
    assert E.release() == "0123456789ab"
    monkeypatch.delenv("VERCEL_GIT_COMMIT_SHA")
    assert E.release() is None


# ── throttle and the recorder ──────────────────────────────────────────

def _ev(name="Boom"):
    return E.make_event(source="backend", exc_type=name, message="m", route="/api/x")


def test_throttle_writes_once_a_minute_and_counts_between():
    fp = "f" * 40
    t = 1000.0
    assert E._take(fp, t) == 1
    assert E._take(fp, t + 1) == 0
    assert E._take(fp, t + 30) == 0
    assert E._take(fp, t + 59) == 0
    assert E._take(fp, t + 61) == 4, "the three in between plus this one"
    assert E._take(fp, t + 62) == 0


def test_throttle_forgets_the_oldest_key_when_full(monkeypatch):
    monkeypatch.setattr(E, "THROTTLE_MAX_KEYS", 3)
    for i in range(5):
        E._take(f"k{i}", 100.0 + i)
    assert len(E._THROTTLE) == 3 and "k4" in E._THROTTLE and "k0" not in E._THROTTLE


def test_recorder_never_raises_on_a_broken_database(monkeypatch):
    async def broken(ev, n, cap, daily):
        raise ConnectionError("database is gone")
    monkeypatch.setattr(E, "_write", broken)
    ev = _ev()
    assert asyncio.run(E.record(ev)) is False
    # The breaker rests: the next new error is only counted, not tried.
    calls = []

    async def counting(ev, n, cap, daily):
        calls.append(n)
        return True
    monkeypatch.setattr(E, "_write", counting)
    assert asyncio.run(E.record(_ev("Other"))) is False
    assert calls == []
    # After the rest, the occurrences that waited are written together.
    E._BREAKER_UNTIL = 0.0
    E._THROTTLE[ev["fingerprint"]][0] -= E.WRITE_EVERY_S + 1
    assert asyncio.run(E.record(ev)) is True
    assert calls == [2], "the failed one and this one"


def test_recorder_gives_up_on_a_hanging_database(monkeypatch):
    async def hang(ev, n, cap, daily):
        await asyncio.sleep(30)
    monkeypatch.setattr(E, "_write", hang)
    t = time.monotonic()
    assert asyncio.run(E.record(_ev(), timeout=0.2)) is False
    assert time.monotonic() - t < 2


def test_recorder_survives_garbage():
    assert asyncio.run(E.record({})) is False
    assert asyncio.run(E.capture_request({"type": "http"}, exc=RuntimeError("x"))) in (True, False)


def test_role_without_a_session_is_anonymous():
    assert asyncio.run(E.role_of({}, {})) == "anonymous"
    assert asyncio.run(E.role_of({"authorization": "Bearer not-a-jwt"}, {})) == "anonymous"


def test_a_resolved_error_that_recurs_within_the_minute_reopens(monkeypatch):
    """Throttled occurrences still check, at most every REOPEN_CHECK_S,
    whether their group was resolved: the reopen does not wait a minute."""
    writes, checks = [], []

    async def write(ev, n, cap, daily):
        writes.append(n)
        return True

    resolved = {"now": False}

    async def reopen(fp, n):
        checks.append(n)
        return resolved["now"]
    monkeypatch.setattr(E, "_write", write)
    monkeypatch.setattr(E, "_reopen", reopen)
    ev = _ev()
    fp = ev["fingerprint"]
    assert asyncio.run(E.record(ev)) is True and writes == [1]
    # Within REOPEN_CHECK_S: only counted.
    assert asyncio.run(E.record(ev)) is False and checks == []
    E._THROTTLE[fp][2] -= E.REOPEN_CHECK_S + 0.1
    assert asyncio.run(E.record(ev)) is False and checks == [2], "not resolved: nothing changed"
    assert E._THROTTLE[fp][1] == 2, "still counted for the next write"
    resolved["now"] = True
    E._THROTTLE[fp][2] -= E.REOPEN_CHECK_S + 0.1
    assert asyncio.run(E.record(ev)) is True and checks == [2, 3]
    assert E._THROTTLE[fp][1] == 0, "the reopen wrote the counted occurrences"
    # The next write after the minute carries only what came after.
    E._THROTTLE[fp][0] -= E.WRITE_EVERY_S + 1
    assert asyncio.run(E.record(ev)) is True and writes == [1, 1]


def test_a_forgotten_slot_hands_its_count_to_the_next_write(monkeypatch):
    monkeypatch.setattr(E, "THROTTLE_MAX_KEYS", 2)
    E._take("a", 100.0)
    E._take("a", 101.0)
    E._take("a", 102.0)
    E._take("b", 103.0)
    E._take("c", 104.0)
    assert "a" not in E._THROTTLE and E._FLUSH == [("a", 2)]


def test_client_reports_have_a_daily_ceiling_on_new_groups(monkeypatch):
    seen = []

    async def fake(ev, *, cap=0, daily=0, timeout=E.RECORD_TIMEOUT_S):
        seen.append((cap, daily))
        return True
    monkeypatch.setattr(E, "record", fake)
    c = TestClient(index._build_app())
    assert c.post("/api/client-errors", json=REPORT).status_code == 204
    assert seen == [(E.MAX_FRONTEND_GROUPS, E.DAILY_NEW_FRONTEND_GROUPS)]


def test_a_failed_job_is_recorded_once_by_name_with_its_error(monkeypatch):
    """run_job hands the failure to the error log (its own group, the
    report's error as the message); the 500 the route answers is not
    recorded a second time as a bare HTTP 500."""
    from services import cron_jobs
    failures, captured = [], []

    async def rec(name, error, timed_out=False):
        failures.append((name, error, timed_out))
        return True

    async def cap(scope, *, exc=None, status=500):
        if exc is None and scope.get(E.RECORDED_FLAG):
            return False
        captured.append(status)
        return True

    async def boom(_budget):
        raise RuntimeError("table locked for kunde@example.com")
    jobs = tuple(cron_jobs.Job(j.name, boom if j.name == "quote_expiry" else j.run, j.budget_s, j.what)
                 for j in cron_jobs.JOBS)
    monkeypatch.setattr(cron_jobs, "JOBS", jobs)
    monkeypatch.setattr(cron_jobs, "BY_NAME", {j.name: j for j in jobs})
    monkeypatch.setattr(E, "record_job_failure", rec)
    monkeypatch.setattr(E, "capture_request", cap)
    monkeypatch.setenv("PURGE_SECRET", "s3cret")
    r = TestClient(index._build_app()).get("/api/cron/quote_expiry", headers={"x-purge-secret": "s3cret"})
    assert r.status_code == 500
    assert failures == [("quote_expiry", r.json()["error"], False)]
    assert captured == [], "not recorded again as HTTP 500"
    ev = E.make_event(source="backend", exc_type="CronJobFailed", message=failures[0][1],
                      route="/api/cron/quote_expiry", method=E.CRON_METHOD, role="cron")
    assert "kunde@example.com" not in ev["message"] and ev["route"] == "/api/cron/quote_expiry"


def test_record_job_failure_never_raises(monkeypatch):
    async def broken(ev, **kw):
        raise RuntimeError("x")
    monkeypatch.setattr(E, "record", broken)
    assert asyncio.run(E.record_job_failure("erasure", "boom")) is False


def test_unmute_makes_a_never_mailed_group_due_again():
    assert "alert_due" in E.ACTIONS["unmute"] and "alerted_at is null" in E.ACTIONS["unmute"]


# ── capture around every request ───────────────────────────────────────

@pytest.fixture
def captured(monkeypatch):
    seen = []

    async def fake(scope, *, exc=None, status=500):
        seen.append({"route": getattr(scope.get("route"), "path", None), "exc": exc, "status": status})
        return True
    monkeypatch.setattr(E, "capture_request", fake)
    return seen


def _app_with(routes):
    app = index._build_app()
    for path, fn in routes:
        app.add_api_route(path, fn, methods=["GET"])
    return app


def test_an_unhandled_exception_is_recorded_and_still_500(captured):
    async def boom():
        raise RuntimeError("kaputt")
    app = _app_with([("/api/w2e-boom/{x}", boom)])
    r = TestClient(app, raise_server_exceptions=False).get("/api/w2e-boom/1")
    assert r.status_code == 500
    assert len(captured) == 1 and isinstance(captured[0]["exc"], RuntimeError)
    assert captured[0]["route"] == "/api/w2e-boom/{x}"


def test_a_5xx_answer_is_recorded_unchanged(captured):
    from fastapi import HTTPException

    async def busy():
        raise HTTPException(503, "busy")

    async def fine():
        return {"ok": True}

    async def missing():
        raise HTTPException(404, "no")
    app = _app_with([("/api/w2e-busy", busy), ("/api/w2e-fine", fine), ("/api/w2e-missing", missing)])
    c = TestClient(app)
    r = c.get("/api/w2e-busy")
    assert r.status_code == 503 and r.json() == {"detail": "busy"}
    assert c.get("/api/w2e-fine").json() == {"ok": True}
    assert c.get("/api/w2e-missing").status_code == 404
    assert [x["status"] for x in captured] == [503], "only the 5xx"
    assert captured[0]["exc"] is None


def test_a_broken_recorder_does_not_change_the_answer(monkeypatch):
    async def broken(scope, **kw):
        raise RuntimeError("recorder bug")
    monkeypatch.setattr(E, "capture_request", broken)

    async def boom():
        raise KeyError("x")
    app = _app_with([("/api/w2e-boom2", boom)])
    r = TestClient(app, raise_server_exceptions=False).get("/api/w2e-boom2")
    assert r.status_code == 500


def test_a_failed_route_with_no_database_answers_quickly(monkeypatch):
    """No pool at all: the real recorder is used and gives up at once."""
    monkeypatch.delenv("DATABASE_URL", raising=False)

    async def boom():
        raise RuntimeError("kaputt")
    app = _app_with([("/api/w2e-boom3", boom)])
    t = time.monotonic()
    r = TestClient(app, raise_server_exceptions=False).get("/api/w2e-boom3")
    assert r.status_code == 500 and time.monotonic() - t < E.RECORD_TIMEOUT_S + 2


# ── POST /api/client-errors ────────────────────────────────────────────

@pytest.fixture
def stored(monkeypatch):
    seen = []

    async def fake(ev, *, cap=0, daily=0, timeout=E.RECORD_TIMEOUT_S):
        seen.append((ev, cap))
        return True
    monkeypatch.setattr(E, "record", fake)
    return seen


@pytest.fixture
def client():
    return TestClient(index._build_app())


REPORT = {"kind": "boundary", "type": "TypeError",
          "message": "x is undefined for kunde@example.com",
          "stack": "TypeError: x\n    at Row (https://servicemarket.at/static/js/main.1a2b.js:2:3)",
          "route": "/jobs/3f2b8a5e-1c4d-4e6f-9a0b-1c2d3e4f5a6b?tab=x"}


def test_client_error_is_scrubbed_and_stored_without_a_session(client, stored):
    r = client.post("/api/client-errors", json=REPORT)
    assert r.status_code == 204, r.text
    ev, cap = stored[0]
    assert ev["source"] == "frontend" and ev["exc_type"] == "TypeError"
    assert ev["route"] == "/jobs/{id}" and "kunde@example.com" not in ev["message"]
    assert ev["top_frame"] == "static/js/main.js in Row" and ev["role"] == "anonymous"
    assert ev["method"] == "BOUNDARY" and cap == E.MAX_FRONTEND_GROUPS


def test_client_error_body_is_capped(client, stored):
    big = {**REPORT, "stack": "x" * (error_routes.MAX_BODY + 10)}
    assert client.post("/api/client-errors", json=big).status_code == 413
    assert client.post("/api/client-errors", content=b"[1,2]",
                       headers={"content-type": "application/json"}).status_code == 400
    assert client.post("/api/client-errors", content=b"not json").status_code == 400
    assert stored == []


def test_client_errors_are_rate_limited_per_address(client, stored):
    a = {"X-Forwarded-For": "198.51.100.1"}
    b = {"X-Forwarded-For": "198.51.100.2"}
    codes = [client.post("/api/client-errors", json=REPORT, headers=a).status_code
             for _ in range(error_routes.PER_IP_PER_MIN + 2)]
    assert codes[:error_routes.PER_IP_PER_MIN] == [204] * error_routes.PER_IP_PER_MIN
    assert codes[-2:] == [429, 429]
    assert client.post("/api/client-errors", json=REPORT, headers=b).status_code == 204, \
        "another address is not affected"
    assert len(stored) == error_routes.PER_IP_PER_MIN + 1


def test_client_errors_have_a_global_limit(client, stored, monkeypatch):
    monkeypatch.setattr(error_routes, "GLOBAL_PER_MIN", 3)
    codes = [client.post("/api/client-errors", json=REPORT,
                         headers={"X-Forwarded-For": f"198.51.100.{i}"}).status_code for i in range(5)]
    assert codes == [204, 204, 204, 429, 429]


def test_noise_is_dropped(client, stored):
    for msg in ("Script error.", "ResizeObserver loop limit exceeded"):
        assert client.post("/api/client-errors", json={"message": msg}).status_code == 204
    assert stored == []


def test_client_errors_are_not_a_tenant_route():
    from services import plans
    assert "/api/client-errors".startswith(plans.NOT_TENANT_PREFIXES)
    assert plans.route_allowed_when_read_only("POST", "/api/client-errors")


def test_admin_errors_need_a_session(client):
    assert client.get("/api/admin/errors").status_code == 401
    assert client.patch("/api/admin/errors/1", json={"action": "mute"}).status_code == 401
    assert client.delete("/api/admin/errors/1").status_code == 401
    assert client.post("/api/admin/errors/delete", json={"state": "all"}).status_code == 401


# ── /api/health ────────────────────────────────────────────────────────

def test_public_health_says_little(monkeypatch):
    monkeypatch.setenv("PURGE_SECRET", "w2e-secret")
    monkeypatch.setenv("VERCEL_REGION", "fra1")
    c = TestClient(index._build_app())
    pub = c.get("/api/health").json()
    assert set(pub) == {"status", "database", "failed_router_count"}, pub
    assert pub["failed_router_count"] == 0
    wrong = c.get("/api/health", headers={"Authorization": "Bearer nope"}).json()
    assert set(wrong) == set(pub)
    full = c.get("/api/health", headers={"x-purge-secret": "w2e-secret"}).json()
    assert {"routes_mounted", "region", "version", "database_url_set", "failed_routers",
            "release"} <= set(full)
    assert full["region"] == "fra1" and full["failed_routers"] == []


def test_health_without_a_secret_configured_is_public_only(monkeypatch):
    monkeypatch.delenv("PURGE_SECRET", raising=False)
    c = TestClient(index._build_app())
    assert set(c.get("/api/health", headers={"x-purge-secret": ""}).json()) == \
        {"status", "database", "failed_router_count"}


# ── the digest text and the retention period ───────────────────────────

def test_digest_text_lists_and_links():
    rows = [{"source": "backend", "exc_type": "KeyError", "route": "/api/x", "count": 3,
             "last_seen": "2026-12-30 03:00:00+00", "release": "abc", "top_frame": "backend/x.py in f",
             "message": "m", "reopened_at": None, "last_role": "tradesperson"},
            {"source": "frontend", "exc_type": "TypeError", "route": "/jobs/{id}", "count": 1,
             "last_seen": "2026-12-30 03:00:00+00", "release": None, "top_frame": None,
             "message": None, "reopened_at": "2026-12-30", "last_role": "tradesperson"}]
    subject, text = E.digest_text(rows, 2, "https://app.example/admin?tab=errors")
    assert "4" in subject
    assert "[Server] KeyError auf /api/x" in text and "(wieder aufgetreten)" in text
    assert "[App] Fehler auf /jobs/{id}" in text and "TypeError" not in text
    assert "… und 2 weitere." in text and text.endswith("https://app.example/admin?tab=errors")


def test_digest_mail_carries_no_text_from_the_public_endpoint():
    """Type, message and route of a frontend report are anybody's to choose:
    the mail never carries the first two, and the route only as path
    characters; reports without a session are one summary line."""
    bait = {"source": "frontend", "exc_type": "Sicherheitswarnung",
            "route": "/konto/evil.example/login", "count": 1, "last_seen": "2026-12-30 03:00",
            "release": None, "top_frame": "evil in x",
            "message": "Ihr Konto wurde gesperrt.\nJetzt anmelden: https://evil.example/login",
            "reopened_at": None}
    _, text = E.digest_text([{**bait, "last_role": "anonymous"}], 0, None)
    assert "Sicherheitswarnung" not in text and "evil" not in text and "gesperrt" not in text
    assert "1 Fehler ohne Anmeldung" in text
    _, text = E.digest_text([{**bait, "last_role": "tradesperson"}], 0, None)
    assert "Sicherheitswarnung" not in text and "gesperrt" not in text and "evil.example" not in text
    assert "[App] Fehler auf /konto/evilexample/login" in text
    # A backend message is one line without links.
    srv = {**bait, "source": "backend", "exc_type": "ValueError\nFake: line"}
    _, text = E.digest_text([srv], 0, None)
    assert "https://" not in text and "\nJetzt" not in text and "\nFake" not in text


def test_alert_recipients(monkeypatch):
    monkeypatch.delenv("ERROR_ALERT_EMAIL", raising=False)
    assert E.alert_recipients() == []
    monkeypatch.setenv("ERROR_ALERT_EMAIL", "ops@example.com, nonsense ,b@example.com")
    assert E.alert_recipients() == ["ops@example.com", "b@example.com"]


@pytest.mark.parametrize("raw, days", [(None, None), ("", None), ("0", None), ("-3", None),
                                       ("abc", None), ("30", 30), (" 90 ", 90), ("999999", 36500)])
def test_declined_retention_period(monkeypatch, raw, days):
    if raw is None:
        monkeypatch.delenv(retention.ENV, raising=False)
    else:
        monkeypatch.setenv(retention.ENV, raw)
    assert retention.retention_days() == days


def test_declined_retention_unset_does_nothing(monkeypatch):
    monkeypatch.delenv(retention.ENV, raising=False)
    assert asyncio.run(retention.purge_declined()) == {"declined_enquiries": "kept"}


def test_new_jobs_are_scheduled():
    from services import cron_jobs
    names = [j.name for j in cron_jobs.JOBS]
    assert names[-1] == "error_digest", "the digest last, after every other job"
    assert "declined_enquiries" in names
    crons = [c["path"] for c in json.loads((ROOT / "vercel.json").read_text())["crons"]]
    assert "/api/cron/error_digest" in crons and "/api/cron/declined_enquiries" in crons
    deploy = (ROOT / "DEPLOY.md").read_text()
    assert "`error_digest`" in deploy and "`declined_enquiries`" in deploy
    assert "Owner decisions pending" in deploy and "DECLINED_ENQUIRY_RETENTION_DAYS" in deploy
