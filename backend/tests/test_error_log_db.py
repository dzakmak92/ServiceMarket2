"""Own error tracking, the anon RPC clean-up and declined-enquiry retention
against a real database (W2-ERRORS, migration 104).

Runs against a scratch database with migrations through 104:
    DATABASE_URL=postgresql://... python backend/tests/test_error_log_db.py

1. A route that raises is recorded once per fingerprint with the role, not
   the user, and a scrubbed message; the answer stays a plain 500. A second
   occurrence within the minute is counted in process and written with the
   next write. A 5xx answer without an exception is recorded too.
2. POST /api/client-errors stores a frontend group without a session, and
   with the role of a signed-in caller.
3. Admin only: the list and the actions answer 403 to a tradesperson (who
   reported one of the errors) and 401 without a session; nothing in the
   list names a user or a business. The table is closed to anon and
   authenticated.
4. Mute and resolve; a resolved group that comes back is reopened and is
   due for the digest again, a muted one is not.
5. The error_digest job mails the due groups once (a second run sends
   nothing), a reopened group once more, nothing without ERROR_ALERT_EMAIL;
   a mail that does not go out leaves them due. Groups unseen for 90 days
   are deleted.
6. /api/health: status, database and the failed-router count for anyone;
   the rest for an admin session.
7. Migration 104's revokes: anon and authenticated cannot execute the
   backend's functions; anon still can the four Prospector RPCs; the
   backend's own role still calls them all; a function created later gets
   no EXECUTE for anon.
8. Declined enquiries: with no period set the job keeps them; with one, it
   deletes the due ones of every business and keeps a recent one, one
   filed as spam, one with a quote, an open one.
"""
from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
SECRET = f"errors-local-only-{PID}"
os.environ.setdefault("JWT_SECRET", "errors-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ["PURGE_SECRET"] = SECRET
os.environ["FRONTEND_URL"] = "https://app.errors-local.test"
os.environ["VERCEL_GIT_COMMIT_SHA"] = "feedc0ffee1234567890"
for k in ("REGISTER_MAX_PER_IP", "VERCEL", "TURNSTILE_SITE_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_KEY",
          "RESEND_API_KEY", "SMTP_HOST", "MAIL_FROM", "ERROR_ALERT_EMAIL",
          "DECLINED_ENQUIRY_RETENTION_DAYS"):
    os.environ.pop(k, None)
os.environ["REGISTER_MAX_PER_IP"] = "0"


async def _search_path():
    import asyncpg
    con = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        if await con.fetchval("select to_regnamespace('extensions') is not null"):
            await con.execute("do $$ begin execute format('alter database %I set search_path = public, extensions', "
                              "current_database()); end $$")
    finally:
        await con.close()


asyncio.run(_search_path())

from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from routes import error_routes  # noqa: E402
from services import error_log, mailer  # noqa: E402

PW = "Sichergenug!23"
AUTH = {"Authorization": f"Bearer {SECRET}"}
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


async def _boom():
    raise RuntimeError("kaputt für kunde@example.com, Tel. +43 664 1234567")


async def _busy():
    raise HTTPException(503, "busy")


entry.app.add_api_route("/api/w2e-test/boom/{x}", _boom, methods=["GET"])
entry.app.add_api_route("/api/w2e-test/busy", _busy, methods=["GET"])


def login(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code < 400, r.text[:200]


def business(c, tag):
    email = f"errors-{tag}-{PID}@errors-local.example.com"
    c.cookies.clear()
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": "Inhaber Test",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    login(c, email)
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": "Inhaber Test", "company_name": f"Fehler {tag} {PID}", "lang": "de",
        "trades": ["painting"]})
    assert r.status_code < 400, r.text[:200]
    row = c.portal.call(pg.fetchrow,
                        "select u.id::text as user_id, p.id::text as pro_id from users u "
                        "join pro_profiles p on p.user_id = u.id where u.email = $1", email)
    return {**dict(row), "email": email}


class FakeMail:
    def __init__(self, status=mailer.SENT):
        self.sent: list[dict] = []
        self.status = status

    async def send_status(self, **kw):
        self.sent.append(kw)
        return self.status


REAL_SEND = mailer.send_status


def group(q, exc_type):
    return q(pg.fetchrow, f"select {error_log.COLUMNS}, alert_due from error_events "
                          "where exc_type = $1", exc_type)


def age(q, exc_type):
    """Pretend the throttle's minute has passed for every group."""
    for slot in error_log._THROTTLE.values():
        slot[0] -= error_log.WRITE_EVERY_S + 1


with TestClient(entry.app, raise_server_exceptions=False) as c:
    q = c.portal.call
    a = business(c, "a")
    b = business(c, "b")
    owner = business(c, "owner")
    q(pg.execute, "update users set role = 'admin' where id = $1::uuid", owner["user_id"])

    # ── 1. backend capture ─────────────────────────────────────────────
    print("\n── 1. a route that raises ──")
    error_log.reset_state()
    login(c, a["email"])
    r = c.get("/api/w2e-test/boom/1")
    check(r.status_code == 500, f"the answer is a plain 500 ({r.status_code})")
    g = group(q, "RuntimeError")
    check(g is not None and g["count"] == 1 and g["source"] == "backend"
          and g["route"] == "/api/w2e-test/boom/{x}" and g["last_status"] == 500 and g["last_method"] == "GET",
          f"recorded with the route template ({dict(g) if g else None})")
    check(g and g["last_role"] == "tradesperson", f"with the role ({g and g['last_role']})")
    check(g and "kunde@example.com" not in (g["message"] or "") and "1234567" not in (g["message"] or "")
          and "<email>" in g["message"], f"the message is scrubbed ({g and g['message']})")
    check(g and g["release"] == "feedc0ffee12" and g["top_frame"] and "_boom" in g["top_frame"],
          f"release and top frame ({g and g['release']}, {g and g['top_frame']})")
    frames = error_log.row_out(g)["frames"] if g else []
    check(bool(frames) and all(not f.startswith("/") for f in frames), f"frames without machine paths ({frames})")
    for i in range(3):
        c.get(f"/api/w2e-test/boom/{i + 2}")
    check(group(q, "RuntimeError")["count"] == 1, "three more within the minute: counted, not written")
    age(q, "RuntimeError")
    c.cookies.clear()
    c.get("/api/w2e-test/boom/9")
    g = group(q, "RuntimeError")
    check(g["count"] == 5 and g["last_role"] == "anonymous",
          f"the next write adds them all, with this caller's role ({g['count']}, {g['last_role']})")
    check(q(pg.fetchval, "select count(*) from error_events where exc_type = 'RuntimeError'") == 1,
          "one row per fingerprint")
    r = c.get("/api/w2e-test/busy")
    g503 = group(q, "HTTP 503")
    check(r.status_code == 503 and g503 and g503["route"] == "/api/w2e-test/busy",
          "a 503 answer without an exception is recorded")
    cols = set(q(pg.fetchval, "select array_agg(column_name::text) from information_schema.columns "
                              "where table_name = 'error_events'"))
    check(not cols & {"user_id", "pro_id", "email", "ip"}, f"no column names a person ({sorted(cols)})")

    # ── 2. client errors ───────────────────────────────────────────────
    print("\n── 2. POST /api/client-errors ──")
    error_routes.reset_limits()
    c.cookies.clear()
    rep = {"kind": "boundary", "type": "TypeError", "message": "x of undefined (iban AT611904300234573201)",
           "stack": "TypeError: x\n    at JobRow (https://app.errors-local.test/static/js/main.1a2b3c4d.js:2:77)",
           "route": "/jobs/7?tab=akte"}
    r = c.post("/api/client-errors", json=rep)
    fe = group(q, "TypeError")
    check(r.status_code == 204 and fe and fe["source"] == "frontend" and fe["route"] == "/jobs/{n}"
          and fe["last_role"] == "anonymous" and "AT6119" not in (fe["message"] or ""),
          f"stored without a session, scrubbed ({dict(fe) if fe else r.status_code})")
    login(c, b["email"])
    rep2 = {**rep, "type": "RangeError"}
    r = c.post("/api/client-errors", json=rep2)
    fe2 = group(q, "RangeError")
    check(r.status_code == 204 and fe2 and fe2["last_role"] == "tradesperson",
          "a signed-in caller's role is attached")

    # ── 3. admin only ──────────────────────────────────────────────────
    print("\n── 3. admin only ──")
    gid = group(q, "RuntimeError")["id"]
    login(c, b["email"])
    check(c.get("/api/admin/errors").status_code == 403, "a tradesperson may not list the errors")
    check(c.patch(f"/api/admin/errors/{gid}", json={"action": "resolve"}).status_code == 403,
          "nor change one, even one their own session caused")
    c.cookies.clear()
    check(c.get("/api/admin/errors").status_code == 401, "without a session: 401")
    check(group(q, "RuntimeError")["resolved_at"] is None, "nothing was changed by the refused calls")
    login(c, owner["email"])
    r = c.get("/api/admin/errors", params={"state": "all"})
    body = r.json()
    types = {i["exc_type"] for i in body.get("items", [])}
    check(r.status_code == 200 and {"RuntimeError", "HTTP 503", "TypeError", "RangeError"} <= types,
          f"the admin sees every group ({r.status_code} {sorted(types)})")
    text = str(body)
    check(a["email"] not in text and b["email"] not in text and a["user_id"] not in text
          and a["pro_id"] not in text and b["pro_id"] not in text,
          "nothing in the list names a user or a business")
    r = c.get("/api/admin/errors", params={"source": "frontend", "state": "all"})
    check({i["source"] for i in r.json()["items"]} == {"frontend"}, "filtered by source")
    for role in ("anon", "authenticated"):
        has = q(pg.fetchval, "select exists (select 1 from pg_roles where rolname = $1)", role)
        if has:
            check(not q(pg.fetchval, "select has_table_privilege($1, 'error_events', 'select')", role),
                  f"error_events is closed to {role}")

    # ── 4. mute, resolve, reopen ───────────────────────────────────────
    print("\n── 4. mute, resolve, reopen ──")
    r = c.patch(f"/api/admin/errors/{gid}", json={"action": "resolve"})
    check(r.status_code == 200 and r.json()["state"] == "resolved", f"resolved ({r.status_code})")
    r = c.get("/api/admin/errors")
    check(gid not in {i["id"] for i in r.json()["items"]} and r.json()["counts"]["resolved"] >= 1,
          "gone from the open list, counted as resolved")
    check(c.patch(f"/api/admin/errors/{gid}", json={"action": "delete"}).status_code == 422, "unknown action: 422")
    check(c.patch("/api/admin/errors/999999999", json={"action": "mute"}).status_code == 404, "unknown id: 404")
    q(pg.execute, "update error_events set alert_due = false")
    age(q, "RuntimeError")
    c.get("/api/w2e-test/boom/1")
    g = group(q, "RuntimeError")
    check(g["resolved_at"] is None and g["reopened_at"] is not None and g["alert_due"],
          "a resolved group that comes back is reopened and due for the digest")
    m = c.patch(f"/api/admin/errors/{g503['id']}", json={"action": "mute"}).json()
    check(m["state"] == "muted", "muted")
    q(pg.execute, "update error_events set resolved_at = now() where id = $1", g503["id"])
    age(q, "HTTP 503")
    c.get("/api/w2e-test/busy")
    g5 = group(q, "HTTP 503")
    check(g5["muted_at"] is not None and not g5["alert_due"] and g5["count"] == 2,
          "a muted group is counted but never due")
    check(c.patch(f"/api/admin/errors/{g503['id']}", json={"action": "unmute"}).json()["state"] == "open",
          "unmuted")

    # ── 5. the digest ──────────────────────────────────────────────────
    print("\n── 5. error_digest ──")
    q(pg.execute, "update error_events set alert_due = true where exc_type in ('TypeError', 'RangeError')")
    due = q(pg.fetchval, "select count(*) from error_events where alert_due and muted_at is null")
    fake = FakeMail()
    mailer.send_status = fake.send_status
    try:
        r = c.get("/api/cron/error_digest", headers=AUTH)
        check(r.status_code == 200 and r.json()["result"].get("error_alerts") == "off" and not fake.sent,
              "no ERROR_ALERT_EMAIL: no mail")
        check(q(pg.fetchval, "select count(*) from error_events where alert_due and muted_at is null") == due,
              "and what is due stays due")
        os.environ["ERROR_ALERT_EMAIL"] = "alerts@errors-local.example.com"
        fake.status = mailer.REFUSED
        r = c.get("/api/cron/error_digest", headers=AUTH)
        check(r.json()["result"].get("error_alerts") == "not_sent" and len(fake.sent) == 1
              and q(pg.fetchval, "select count(*) from error_events where alert_due") >= due,
              "a mail that did not go out leaves them due")
        fake.sent.clear()
        fake.status = mailer.SENT
        r = c.get("/api/cron/error_digest", headers=AUTH)
        res = r.json()["result"]
        check(r.status_code == 200 and res.get("error_alerts_mailed") == due and len(fake.sent) == 1,
              f"one mail with the {due} due groups ({res}, {len(fake.sent)} mails)")
        mail = fake.sent[0] if fake.sent else {}
        check(mail.get("to") == "alerts@errors-local.example.com"
              and "RuntimeError" in mail.get("text", "") and "(wieder aufgetreten)" in mail.get("text", "")
              and "https://app.errors-local.test/admin?tab=errors" in mail.get("text", "")
              and "kunde@example.com" not in mail.get("text", ""),
              "the mail lists them, marks the reopened one, links the admin, has no personal data")
        r = c.get("/api/cron/error_digest", headers=AUTH)
        check(r.json()["result"].get("error_alerts_mailed") == 0 and len(fake.sent) == 1,
              "a second digest sends nothing: each group is mailed once")
        login(c, owner["email"])
        c.patch(f"/api/admin/errors/{gid}", json={"action": "resolve"})
        age(q, "RuntimeError")
        c.get("/api/w2e-test/boom/1")
        r = c.get("/api/cron/error_digest", headers=AUTH)
        check(r.json()["result"].get("error_alerts_mailed") == 1 and len(fake.sent) == 2,
              "a group that came back after being resolved is mailed once more")
        # Retention.
        q(pg.execute, "update error_events set last_seen = now() - interval '91 days' where exc_type = 'RangeError'")
        r = c.get("/api/cron/error_digest", headers=AUTH)
        check(r.json()["result"].get("error_events_deleted") == 1 and group(q, "RangeError") is None
              and group(q, "TypeError") is not None,
              "a group unseen for 90 days is deleted, a recent one stays")
    finally:
        mailer.send_status = REAL_SEND
        os.environ.pop("ERROR_ALERT_EMAIL", None)

    # ── 6. health ──────────────────────────────────────────────────────
    print("\n── 6. /api/health ──")
    c.cookies.clear()
    h = c.get("/api/health").json()
    check(h == {"status": "ok", "database": "connected", "failed_router_count": 0},
          f"anyone: status, database, the failed-router count ({h})")
    login(c, b["email"])
    check(set(c.get("/api/health").json()) == set(h), "a tradesperson: the same")
    login(c, owner["email"])
    h = c.get("/api/health").json()
    check({"routes_mounted", "region", "version", "database_url_set", "failed_routers"} <= set(h)
          and h["failed_routers"] == [] and h["release"] == "feedc0ffee12",
          f"an admin: the rest ({sorted(h)})")

    # ── 7. revoked functions ───────────────────────────────────────────
    print("\n── 7. anon RPC clean-up ──")
    has_anon = q(pg.fetchval, "select exists (select 1 from pg_roles where rolname = 'anon')")
    has_auth = q(pg.fetchval, "select exists (select 1 from pg_roles where rolname = 'authenticated')")
    check(has_anon and has_auth, "the scratch database has the Supabase roles")
    backend_fns = ["next_invoice_number(uuid,int)", "next_job_number(uuid)", "prospect_hash(text)",
                   "recalc_quote(uuid)", "prospector_check_secret(text)"]
    rpcs = ["prospector_ingest(text,jsonb,jsonb)", "prospector_web_update(text,jsonb)"]
    for fn in backend_fns:
        if not q(pg.fetchval, "select to_regprocedure($1) is not null", fn):
            check(False, f"{fn} exists")
            continue
        check(not q(pg.fetchval, "select has_function_privilege('anon', $1, 'execute')", fn)
              and not q(pg.fetchval, "select has_function_privilege('authenticated', $1, 'execute')", fn),
              f"{fn}: anon and authenticated may not execute it")
        check(q(pg.fetchval, "select has_function_privilege(current_user, $1, 'execute')", fn),
              f"{fn}: the backend's role still may")
    for fn in rpcs:
        check(q(pg.fetchval, "select has_function_privilege('anon', $1, 'execute')", fn)
              and not q(pg.fetchval, "select has_function_privilege('authenticated', $1, 'execute')", fn),
              f"{fn}: the Prospector tools' anon key still may, authenticated not")
    check(q(pg.fetchval, "select prospect_hash('x') is not null"), "the backend calls a revoked function")

    async def as_anon():
        async with pg.transaction() as con:
            await con.execute("set local role anon")
            try:
                await con.fetchval("select prospect_hash('x')")
                return "allowed"
            except Exception as exc:  # noqa: BLE001
                return type(exc).__name__
    check(q(as_anon) == "InsufficientPrivilegeError", "as anon the same call is refused")

    async def later_function():
        async with pg.transaction() as con:
            await con.execute(f"create function w2e_later_{PID}() returns int language sql as 'select 1'")
            ok = await con.fetchval(f"select has_function_privilege('anon', 'w2e_later_{PID}()', 'execute')")
            await con.execute(f"drop function w2e_later_{PID}()")
            return ok
    check(q(later_function) is False, "a function created later is not executable by anon")

    # ── 8. declined enquiries ──────────────────────────────────────────
    print("\n── 8. declined enquiries ──")

    def enquiry(who, title, days=None, spam=False, quote=False):
        login(c, who["email"])
        r = c.post("/api/jobs/from-lead", json={"title": title, "source": "phone",
                                                 "customer": {"name": f"Frau {title}"}})
        assert r.status_code == 201, r.text[:200]
        jid = str(r.json()["job"]["id"])
        if spam:
            r = c.post(f"/api/jobs/{jid}/spam")
            assert r.status_code == 200, r.text[:200]
            q(pg.execute, "update jobs set lead_declined_at = now() - interval '100 days' where id = $1::uuid", jid)
        elif days is not None:
            r = c.post(f"/api/jobs/{jid}/decline", json={})
            assert r.status_code == 200, r.text[:200]
            q(pg.execute, "update jobs set lead_declined_at = now() - make_interval(days => $2) "
                          "where id = $1::uuid", jid, days)
        if quote:
            # A quote drafted before the decline (inserted afterwards, so
            # no trigger moves the lead on first).
            q(pg.execute, "insert into quotes (pro_id, job_id) select pro_id, id from jobs "
                          "where id = $1::uuid", jid)
            check(q(pg.fetchval, "select status::text from jobs where id = $1::uuid", jid) == "cancelled",
                  "the declined enquiry with a quote is still declined")
        return jid

    a_old = enquiry(a, "A alt", days=50)
    b_old = enquiry(b, "B alt", days=50)
    a_new = enquiry(a, "A neu", days=5)
    a_spam = enquiry(a, "A spam", spam=True)
    a_quote = enquiry(a, "A Angebot", days=50, quote=True)
    a_open = enquiry(a, "A offen")
    all_ids = [a_old, b_old, a_new, a_spam, a_quote, a_open]
    alive = lambda: {x["id"] for x in q(pg.fetch, "select id::text from jobs where id = any($1::uuid[])", all_ids)}  # noqa: E731
    r = c.get("/api/cron/declined_enquiries", headers=AUTH)
    check(r.status_code == 200 and r.json()["result"] == {"declined_enquiries": "kept"} and alive() == set(all_ids),
          "no period set: every declined enquiry is kept")
    os.environ["DECLINED_ENQUIRY_RETENTION_DAYS"] = "30"
    try:
        r = c.get("/api/cron/declined_enquiries", headers=AUTH)
        check(r.status_code == 200 and r.json()["result"].get("declined_enquiries_deleted") == 2,
              f"30 days: two are due ({r.json()})")
        check(alive() == {a_new, a_spam, a_quote, a_open},
              "A's and B's old ones go; the recent one, the spam, the one with a quote and the open one stay")
        check(q(pg.fetchval, "select count(*) from lead_events where job_id = any($1::uuid[])", [a_old, b_old]) == 0,
              "their history went with them")
        r = c.get("/api/cron/declined_enquiries", headers=AUTH)
        check(r.json()["result"].get("declined_enquiries_deleted") == 0, "a second run finds nothing")
    finally:
        os.environ.pop("DECLINED_ENQUIRY_RETENTION_DAYS", None)

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
