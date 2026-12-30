"""Admin two-factor login and audit trail against a database (W3-ADMINSEC, migration 106).

Runs against a scratch database with migrations through 106:
    DATABASE_URL=postgresql://... python backend/tests/test_admin_security_db.py

1. Tenants: no two-factor, no audit view, login and changes unchanged, also
   with ADMIN_MFA_REQUIRED=1.
2. An admin's change writes one audit row (actor, action, target, stripped
   details, hashed address); a refused change writes none.
3. ADMIN_MFA_REQUIRED=1: admin routes answer "Zwei-Faktor einrichten"
   until set up; set-up stays reachable.
4. Enrolment: secret, otpauth URI, QR; a wrong first code is refused; the
   right one switches it on, gives ten recovery codes (stored hashed) and
   ends the other sessions.
5. Login needs the code (no session after the password alone); a code is
   accepted once (replay refused); five wrong codes lock out like passwords.
6. Recovery codes are single use; new ones replace the old.
7. A session without the code is refused by admin routes until confirmed;
   refresh keeps the mark; a password reset gives no session.
8. Disabling needs password and code. The owner's SQL reset (DEPLOY.md)
   gets the owner back in without a code.
9. The audit view: admin only, filters, CSV export; retention.
10. One admin's two-factor is the admin's own: another admin's codes and
    settings do not touch it.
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
OWNER = f"w3a-owner-{PID}@adminsec-local.example.com"
ADMIN2 = f"w3a-second-{PID}@adminsec-local.example.com"
TENANT = f"w3a-tenant-{PID}@adminsec-local.example.com"
os.environ.setdefault("JWT_SECRET", "adminsec-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ["ADMIN_EMAILS"] = f"{OWNER},{ADMIN2}"
os.environ["REGISTER_MAX_PER_IP"] = "0"
os.environ.pop("ADMIN_MFA_REQUIRED", None)
os.environ.pop("AUDIT_RETENTION_DAYS", None)
os.environ.pop("VERCEL", None)

from fastapi.testclient import TestClient  # noqa: E402


async def _search_path():
    """A database made from a template loses the template's search path; the
    Prospector's citext casts need the extensions schema on it, as on
    Supabase. Set before the app opens its pool."""
    import asyncpg
    con = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        if await con.fetchval("select to_regnamespace('extensions') is not null"):
            await con.execute("do $$ begin execute format('alter database %I set search_path = public, extensions', "
                              "current_database()); end $$")
    finally:
        await con.close()


asyncio.run(_search_path())

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

import auth  # noqa: E402
from db import pg  # noqa: E402
from services import admin_mfa, cron_jobs, totp  # noqa: E402

PW = "Sichergenug!23"
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


class Clock:
    """The server's TOTP clock, moved by the test instead of waited for."""
    t = 1_900_000_000.0

    @classmethod
    def time(cls):
        return cls.t


totp.time = Clock  # services/totp reads time.time()


def code(secret, steps=0):
    return totp.code_at(secret, Clock.t + 30 * steps)


def reg(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/register", json={"email": email, "password": PW, "name": "W3A Test",
                                           "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code == 201, r.text[:200]
    return r.json()["id"]


def login(c, email, pw=PW):
    c.cookies.clear()
    return c.post("/api/auth/login", json={"email": email, "password": pw})


def q(c, fn, *a):
    return c.portal.call(fn, *a)


def rows(c, sql, *a):
    return q(c, pg.fetch, sql, *a)


def calm(c, *keys):
    """The 15 minutes of a lockout, passed."""
    for k in keys:
        q(c, pg.execute, "delete from platform_settings where key = $1", k)


with TestClient(entry.app) as c:
    owner_id, admin2_id, tenant_id = reg(c, OWNER), reg(c, ADMIN2), reg(c, TENANT)
    q(c, pg.execute, "update users set is_email_verified = true where email = any($1::text[])",
      [OWNER, ADMIN2])

    print("\n── tenants ──")
    r = login(c, TENANT)
    check(r.status_code == 200 and r.json().get("id") == tenant_id and "mfa_required" not in r.json(),
          "a tenant's login is unchanged")
    st = c.get("/api/auth/mfa/status").json()
    check(st["available"] is False and st["enabled"] is False, "no two-factor offered to a tenant")
    check(c.post("/api/auth/mfa/setup").status_code == 403, "a tenant cannot set it up")
    check(c.get("/api/admin/audit").status_code == 403, "a tenant cannot read the audit trail")
    check(c.get("/api/admin/audit/export.csv").status_code == 403, "nor export it")
    os.environ["ADMIN_MFA_REQUIRED"] = "1"
    r = c.patch("/api/profile", json={"name": "W3A Tenant"})
    check(r.status_code == 200, f"ADMIN_MFA_REQUIRED does not touch tenant changes ({r.status_code})")
    os.environ.pop("ADMIN_MFA_REQUIRED")
    n = q(c, pg.fetchval, "select count(*) from admin_audit where actor_id = $1::uuid", tenant_id)
    check(n == 0, "a tenant's own changes are not in the admin trail")

    print("\n── the audit row ──")
    login(c, OWNER)
    r = c.patch(f"/api/admin/users/{tenant_id}/ban", json={"banned": True},
                headers={"X-Forwarded-For": "203.0.113.77"})
    check(r.status_code == 200, "the owner bans the tenant")
    a = rows(c, "select * from admin_audit where actor_id = $1::uuid and action = 'user.ban'", owner_id)
    check(len(a) == 1, "one row for the change")
    row = a[0] if a else {}
    check(row.get("target_type") == "user" and row.get("target_id") == tenant_id
          and row.get("method") == "PATCH" and row.get("route") == "/api/admin/users/{user_id}/ban",
          "action, target and route are recorded")
    check(row.get("ip_hash") and "203.0.113" not in str(row), "the address is kept only as a hash")
    check(TENANT not in str(row.get("details")), "no e-mail address in the details")
    c.patch(f"/api/admin/users/{tenant_id}/ban", json={"banned": False})
    before = q(c, pg.fetchval, "select count(*) from admin_audit")
    r = c.patch("/api/admin/users/00000000-0000-0000-0000-000000000000/ban", json={"banned": True})
    after = q(c, pg.fetchval, "select count(*) from admin_audit")
    check(r.status_code == 404 and after == before, "a refused change writes no row")
    c.get("/api/admin/stats")
    check(q(c, pg.fetchval, "select count(*) from admin_audit") == after, "a read writes no row")
    r = c.post("/api/prospector", json={"name": f"W3A Malerei {PID}", "category_key": "maler",
                                        "country": "AT", "email": "kontakt@malerei.example.com",
                                        "phone": "+43 1 555 0101"})
    pid = r.json().get("id")
    a = rows(c, "select target_id, details from admin_audit where action = 'prospect.create' "
                "and actor_id = $1::uuid", owner_id)
    check(r.status_code == 200 and a and a[0]["target_id"] == pid, "a create names the new id")
    check(a and "malerei.example" not in str(a[0]["details"]) and "555" not in str(a[0]["details"])
          and "W3A Malerei" not in str(a[0]["details"]), "the business's name, mail and phone are not kept")

    print("\n── required mode ──")
    os.environ["ADMIN_MFA_REQUIRED"] = "1"
    r = c.get("/api/admin/stats")
    check(r.status_code == 403 and r.json()["detail"].get("message") == "Zwei-Faktor einrichten"
          and r.json()["detail"].get("code") == "mfa_setup_required", "admin routes: Zwei-Faktor einrichten")
    check(c.get("/api/prospector/stats").status_code == 403, "the Prospector too")
    st = c.get("/api/auth/mfa/status").json()
    check(st["available"] and st["required"] and not st["enabled"], "the status says what is needed")

    print("\n── enrolment ──")
    old_cookies = dict(c.cookies)
    r = c.post("/api/auth/mfa/setup")
    s = r.json()
    secret = s.get("secret", "")
    check(r.status_code == 200 and len(secret) == 32 and s["otpauth_uri"].startswith("otpauth://totp/")
          and secret in s["otpauth_uri"] and (s.get("qr_svg") or "").startswith("data:image/svg"),
          "set-up shows the secret, the otpauth URI and a QR code")
    st = c.get("/api/auth/mfa/status").json()
    check(st["pending"] and not st["enabled"], "pending until confirmed")
    check(c.get("/api/admin/stats").status_code == 403, "still refused while pending")
    r = c.post("/api/auth/mfa/enable", json={"code": "000000" if code(secret) != "000000" else "111111"})
    check(r.status_code == 401, "a wrong first code is refused")
    r = c.post("/api/auth/mfa/enable", json={"code": code(secret)})
    rec = r.json().get("recovery_codes") or []
    check(r.status_code == 200 and len(rec) == 10, "the right code switches it on: ten recovery codes")
    stored = [x["code_hash"] for x in rows(c, "select code_hash from admin_mfa_recovery_codes where user_id = $1::uuid", owner_id)]
    check(len(stored) == 10 and not set(rec) & set(stored)
          and stored[0] == admin_mfa.recovery_hash(owner_id, [x for x in rec if admin_mfa.recovery_hash(owner_id, x) == stored[0]][0]),
          "stored as hashes only")
    check(c.get("/api/admin/stats").status_code == 200, "this session was confirmed by the code")
    check(rows(c, "select 1 from admin_audit where action = 'mfa.enable' and actor_id = $1::uuid", owner_id),
          "switching on is in the trail")
    new_cookies = dict(c.cookies)
    c.cookies.clear()
    c.cookies.update(old_cookies)
    check(c.get("/api/auth/me").status_code == 401, "the other sessions ended")
    c.cookies.clear()
    c.cookies.update(new_cookies)
    check(c.post("/api/auth/mfa/setup").status_code == 409, "a second set-up is refused while on")

    print("\n── login with and without the code ──")
    r = login(c, OWNER)
    body = r.json()
    check(r.status_code == 200 and body.get("mfa_required") is True and body.get("mfa_token")
          and "id" not in body, "the password alone gives a ticket, not a session")
    check(c.get("/api/auth/me").status_code == 401, "no session after the password alone")
    ticket = body["mfa_token"]
    check(c.get("/api/admin/stats", headers={"Authorization": f"Bearer {ticket}"}).status_code == 401,
          "the ticket is not a session")
    r = c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": code(secret)})
    check(r.status_code == 401, "the code used to switch on cannot be used again (same step)")
    Clock.t += 30
    good = code(secret)
    r = c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": good})
    check(r.status_code == 200 and r.json().get("id") == owner_id and r.json().get("is_admin"),
          "ticket and code: signed in")
    check(c.get("/api/admin/stats").status_code == 200, "and the admin routes are open")
    login(c, OWNER)
    r = c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": good})
    check(r.status_code == 401, "replay of a used code refused")
    r = c.post("/api/auth/mfa/login", json={"mfa_token": "x" * 40, "code": code(secret, 1)})
    check(r.status_code == 401, "a forged ticket refused")

    print("\n── lockout ──")
    keys = [f"login_attempt:mfa:{owner_id}", "login_attempt:mfa-ip:unknown"]
    calm(c, *keys)
    Clock.t += 30
    wrong = "123456" if code(secret) != "123456" else "654321"
    codes = [c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": wrong}).status_code
             for _ in range(5)]
    check(codes == [401] * 5, f"five wrong codes ({codes})")
    r = c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": code(secret)})
    check(r.status_code == 429, f"then even the right code waits ({r.status_code})")
    calm(c, *keys)
    r = c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": code(secret)})
    check(r.status_code == 200, "after the window the right code works")

    print("\n── recovery codes ──")
    ticket = login(c, OWNER).json()["mfa_token"]
    r = c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": rec[0].lower()})
    check(r.status_code == 200 and r.json().get("mfa_recovery_used"), "a recovery code signs in")
    check(c.get("/api/auth/mfa/status").json()["recovery_codes_left"] == 9, "nine left")
    check(rows(c, "select 1 from admin_audit where action = 'mfa.recovery_login' and actor_id = $1::uuid", owner_id),
          "its use is in the trail")
    ticket = login(c, OWNER).json()["mfa_token"]
    r = c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": rec[0]})
    check(r.status_code == 401, "the same recovery code is spent")
    r = c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": rec[1]})
    check(r.status_code == 200, "another one works")
    Clock.t += 30
    r = c.post("/api/auth/mfa/recovery-codes", json={"code": rec[2]})
    check(r.status_code == 401, "new recovery codes need a code from the app, not a recovery code")
    calm(c, *keys)
    r = c.post("/api/auth/mfa/recovery-codes", json={"code": code(secret)})
    rec2 = r.json().get("recovery_codes") or []
    check(r.status_code == 200 and len(rec2) == 10 and not set(rec2) & set(rec), "ten new codes")
    ticket = login(c, OWNER).json()["mfa_token"]
    check(c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": rec[3]}).status_code == 401,
          "the old set no longer works")
    calm(c, *keys)

    print("\n── a session without the code ──")
    tv = q(c, pg.fetchval, "select token_version from users where id = $1::uuid", owner_id)
    c.cookies.clear()
    bare = {"Authorization": f"Bearer {auth.create_access_token(owner_id, OWNER, tv)}"}
    r = c.get("/api/admin/stats", headers=bare)
    check(r.status_code == 403 and r.json()["detail"].get("code") == "mfa_step_up",
          "an admin route refuses a session not confirmed with a code")
    check(c.get("/api/auth/me", headers=bare).status_code == 200, "the account itself still works (own business)")
    Clock.t += 30
    r = c.post("/api/auth/mfa/verify", json={"code": code(secret)}, headers=bare)
    check(r.status_code == 200 and c.get("/api/admin/stats").status_code == 200,
          "confirming with a code opens the admin routes")
    check(c.post("/api/auth/refresh").status_code == 200 and c.get("/api/admin/stats").status_code == 200,
          "a refresh keeps the mark")
    os.environ.pop("ADMIN_MFA_REQUIRED")

    print("\n── password reset ──")
    import secrets as _s
    from routes.auth_routes import _hash_token
    tok = _s.token_urlsafe(32)
    q(c, pg.execute, "insert into password_reset_tokens (user_id, token_hash, expires_at) "
      "values ($1::uuid, $2, now() + interval '1 hour')", owner_id, _hash_token(tok))
    c.cookies.clear()
    r = c.post("/api/auth/reset-password", json={"token": tok, "new_password": PW})
    check(r.status_code == 200 and r.json().get("mfa_required") and "access_token" not in c.cookies,
          "a reset gives no session to an admin with two-factor")
    check(login(c, OWNER).json().get("mfa_required"), "the next login still asks for the code")

    print("\n── another admin ──")
    login(c, ADMIN2)
    check(c.get("/api/admin/stats").status_code == 200, "a second admin without two-factor, optional mode")
    s2 = c.post("/api/auth/mfa/setup").json()["secret"]
    Clock.t += 30
    check(c.post("/api/auth/mfa/enable", json={"code": code(s2)}).status_code == 200, "sets up their own")
    owner_row = rows(c, "select secret, last_step from admin_mfa where user_id = $1::uuid", owner_id)[0]
    check(owner_row["secret"] == secret, "the owner's secret is untouched")
    ticket = login(c, OWNER).json()["mfa_token"]
    Clock.t += 30
    check(c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": code(s2)}).status_code == 401
          or code(s2) == code(secret), "the other admin's code does not open the owner's login")
    calm(c, *keys)
    ticket = login(c, OWNER).json()["mfa_token"]
    check(c.post("/api/auth/mfa/login", json={"mfa_token": ticket, "code": rec2[0]}).status_code == 200,
          "the owner's own recovery code does")

    print("\n── the audit view ──")
    login(c, ADMIN2)
    Clock.t += 30
    tk = c.post("/api/auth/login", json={"email": ADMIN2, "password": PW}).json()["mfa_token"]
    c.post("/api/auth/mfa/login", json={"mfa_token": tk, "code": code(s2)})
    r = c.get("/api/admin/audit")
    body = r.json()
    check(r.status_code == 200 and body["total"] >= 5, f"the admin sees the trail ({body.get('total')})")
    acts = {e["action"] for e in body["entries"]}
    check({"user.ban", "prospect.create", "mfa.enable"} <= acts, "with every kind written above")
    by_owner = c.get("/api/admin/audit", params={"actor": owner_id}).json()["entries"]
    check(by_owner and all(e["actor_id"] == owner_id for e in by_owner)
          and by_owner[0]["actor_email"] == OWNER, "filter by actor")
    ban = c.get("/api/admin/audit", params={"action": "user"}).json()["entries"]
    check(ban and all(e["action"].startswith("user.") for e in ban), "filter by action family")
    tgt = c.get("/api/admin/audit", params={"target_type": "user", "target_id": tenant_id}).json()["entries"]
    check(len(tgt) == 2 and all(e["target_id"] == tenant_id for e in tgt), "filter by target")
    from datetime import date, timedelta
    today = date.today()
    future = c.get("/api/admin/audit", params={"from": (today + timedelta(days=2)).isoformat()}).json()
    check(future["total"] == 0, "filter by date: nothing after today")
    span = c.get("/api/admin/audit", params={"from": (today - timedelta(days=1)).isoformat(),
                                             "to": (today + timedelta(days=1)).isoformat()}).json()
    check(span["total"] == body["total"], "filter by date: today's rows")
    check(c.get("/api/admin/audit", params={"from": "gestern"}).status_code == 422, "a bad date is refused")
    f = c.get("/api/admin/audit/facets").json()
    check(any(a["id"] == owner_id for a in f["actors"]) and any(x["action"] == "user.ban" for x in f["actions"]),
          "the filter choices")
    r = c.get("/api/admin/audit/export.csv", params={"action": "user"})
    check(r.status_code == 200 and "text/csv" in r.headers["content-type"]
          and "Aktion" in r.text and "user.ban" in r.text and "prospect.create" not in r.text,
          "CSV export with the same filters")
    n_reads = q(c, pg.fetchval, "select count(*) from admin_audit where route like '/api/admin/audit%'")
    check(n_reads == 0, "reading the trail writes nothing to it")

    print("\n── retention ──")
    q(c, pg.execute, "insert into admin_audit (actor_id, action, method, created_at) "
      "values ($1::uuid, 'test.old', 'POST', now() - interval '400 days')", owner_id)
    total = q(c, pg.fetchval, "select count(*) from admin_audit")
    rep = c.portal.call(cron_jobs.BY_NAME["security_traces"].run, 20.0)
    check(rep.get("admin_audit_deleted") == 0 and q(c, pg.fetchval, "select count(*) from admin_audit") == total,
          "unset: everything is kept")
    os.environ["AUDIT_RETENTION_DAYS"] = "365"
    rep = c.portal.call(cron_jobs.BY_NAME["security_traces"].run, 20.0)
    check(rep.get("admin_audit_deleted") == 1 and q(c, pg.fetchval, "select count(*) from admin_audit") == total - 1,
          "AUDIT_RETENTION_DAYS=365 deletes only the old row")
    os.environ.pop("AUDIT_RETENTION_DAYS")

    print("\n── switching off, and the owner's SQL reset ──")
    login(c, OWNER)
    Clock.t += 30
    tk = login(c, OWNER).json()["mfa_token"]
    c.post("/api/auth/mfa/login", json={"mfa_token": tk, "code": code(secret)})
    Clock.t += 30
    r = c.post("/api/auth/mfa/disable", json={"password": "falsch-falsch", "code": code(secret)})
    check(r.status_code == 401 and c.get("/api/auth/mfa/status").json()["enabled"],
          "switching off needs the password")
    r = c.post("/api/auth/mfa/disable", json={"password": PW, "code": code(secret)})
    check(r.status_code == 200 and not c.get("/api/auth/mfa/status").json()["enabled"],
          "password and code switch it off")
    check(c.get("/api/admin/stats").status_code == 200, "optional mode: the admin routes are open without it")
    check(rows(c, "select 1 from admin_audit where action = 'mfa.disable' and actor_id = $1::uuid", owner_id),
          "switching off is in the trail")
    # The recovery without phone and codes (DEPLOY.md, "Two-factor login"),
    # the two statements as written there.
    login(c, ADMIN2)
    check(login(c, ADMIN2).json().get("mfa_required"), "the second admin's login asks for a code")
    for sql in ("delete from admin_mfa_recovery_codes where user_id = (select id from users where email = $1)",
                "delete from admin_mfa where user_id = (select id from users where email = $1)"):
        q(c, pg.execute, sql, ADMIN2)
    r = login(c, ADMIN2)
    check(r.status_code == 200 and r.json().get("id") == admin2_id, "after the SQL reset: password only")
    check(c.get("/api/admin/stats").status_code == 200, "and the admin routes open (optional mode)")
    check(auth.OWNER_ADMIN_EMAIL in auth._admin_emails(), "the owner address stays admin")

if fails:
    print(f"\n{len(fails)} FAILED")
    sys.exit(1)
print("\nALL OK")
