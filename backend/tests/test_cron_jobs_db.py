"""The nightly jobs called one by one against a real database (W2 ops).

Runs against a scratch database with every migration applied:
    DATABASE_URL=postgresql://... python backend/tests/test_cron_jobs_db.py

1. Every job in services/cron_jobs.JOBS runs alone through /api/cron/<job>
   with the shared secret and answers 200 with its report.
2. Each job is idempotent: a second run succeeds and finds nothing left to
   do (every count is 0; the price index rebuilds to the same cells).
3. The jobs touch only what is due: business A, whose deletion is due, is
   erased; business B, which asked for nothing, keeps its account, profile
   and its recent rate-limit row, while B's old one goes.
4. The dispatcher (/api/me/purge-due) runs them all and reports each.
5. Without the secret nothing runs.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
SECRET = f"cron-local-only-{PID}"
os.environ.setdefault("JWT_SECRET", "cron-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ["PURGE_SECRET"] = SECRET
for k in ("REGISTER_MAX_PER_IP", "VERCEL", "TURNSTILE_SITE_KEY", "SUPABASE_URL",
          "SUPABASE_SERVICE_KEY", "RESEND_API_KEY", "SMTP_HOST"):
    os.environ.pop(k, None)

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import cron_jobs  # noqa: E402

PW = "Sichergenug!23"
AUTH = {"Authorization": f"Bearer {SECRET}"}
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def business(c, email, company):
    c.cookies.clear()
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": "Inhaber Test",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": "Inhaber Test", "company_name": company, "lang": "de",
        "trades": ["painting"]})
    assert r.status_code < 400, r.text[:200]
    return c.portal.call(pg.fetchrow,
                         "select u.id::text as user_id, p.id::text as pro_id from users u "
                         "join pro_profiles p on p.user_id = u.id where u.email = $1", email)


def counts(result: dict) -> dict:
    """The numeric counters of a job's result, nested ones flattened."""
    out = {}
    for k, v in result.items():
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            out[k] = v
        elif isinstance(v, dict):
            out.update({f"{k}.{kk}": vv for kk, vv in counts(v).items()})
    return out


with TestClient(entry.app) as c:
    q = c.portal.call
    a = business(c, f"cron-a-{PID}@cron-local.example.com", f"Cron A {PID}")
    b = business(c, f"cron-b-{PID}@cron-local.example.com", f"Cron B {PID}")

    # A asks for deletion; its grace period is made to have expired.
    c.cookies.clear()
    c.post("/api/auth/login", json={"email": f"cron-a-{PID}@cron-local.example.com", "password": PW})
    r = c.delete("/api/me")
    check(r.status_code < 400, f"A asks for deletion ({r.status_code})")
    q(pg.execute, "update users set deletion_scheduled_for = now() - interval '1 day' "
      "where id = $1::uuid", a["user_id"])
    c.cookies.clear()

    # Old and fresh traces: a lockout counter, and B's calculator rate-limit rows.
    q(pg.execute, "insert into platform_settings (key, value, updated_at) values "
      "($1, $2::jsonb, now() - interval '3 days') on conflict (key) do nothing",
      f"login_attempt:cron-{PID}", json.dumps({"last": "2020-01-01T00:00:00+00:00", "n": 3}))
    calc = q(pg.fetchval, "insert into website_calculators (pro_id, public_key) values "
             "($1::uuid, $2) returning id::text", b["pro_id"], f"cronkey{PID}".ljust(24, "x")[:24])
    q(pg.execute, "insert into calculator_hits (calculator_id, kind, ip_hash, created_at) values "
      "($1::uuid, 'estimate', 'old', now() - interval '5 days'), "
      "($1::uuid, 'estimate', 'new', now())", calc)

    # 5. No secret, nothing runs.
    for path in ("/api/cron/erasure", "/api/me/purge-due"):
        check(c.get(path).status_code == 403, f"{path} refuses without the secret")
    check(q(pg.fetchval, "select deleted_at is null from users where id = $1::uuid", a["user_id"]),
          "nothing was erased by the refused calls")

    # 1. Every job alone.
    first: dict[str, dict] = {}
    for job in cron_jobs.JOBS:
        r = c.get(f"/api/cron/{job.name}", headers=AUTH)
        body = r.json()
        first[job.name] = body.get("result") or {}
        check(r.status_code == 200 and body.get("ok") is True and body.get("job") == job.name,
              f"{job.name} runs alone ({r.status_code} {body.get('error', '')})")

    # 3. Only what was due.
    check(first["erasure"].get("deleted", 0) >= 1 and a["user_id"] in first["erasure"].get("user_ids", []),
          "erasure: A, whose grace period expired, is erased")
    check(b["user_id"] not in first["erasure"].get("user_ids", []), "erasure: B is not in the list")
    check(q(pg.fetchval, "select deleted_at is not null from users where id = $1::uuid", a["user_id"]),
          "A's account row is marked deleted")
    check(q(pg.fetchval, "select deleted_at is null from users where id = $1::uuid", b["user_id"]),
          "B's account is untouched")
    check(q(pg.fetchval, "select business_name from pro_profiles where id = $1::uuid", b["pro_id"])
          == f"Cron B {PID}", "B's business profile is untouched")
    check(first["security_traces"].get("login_attempts_deleted", 0) >= 1,
          "security_traces: the old lockout counter goes")
    check(first["calculator_hits"].get("calculator_hits_deleted", 0) >= 1,
          "calculator_hits: B's old rate-limit row goes")
    check(q(pg.fetchval, "select count(*) from calculator_hits where calculator_id = $1::uuid "
            "and ip_hash = 'new'", calc) == 1, "B's recent rate-limit row stays")

    # 2. A second run of each finds nothing left to do.
    for job in cron_jobs.JOBS:
        r = c.post(f"/api/cron/{job.name}", headers={"x-purge-secret": SECRET})
        body = r.json()
        res = body.get("result") or {}
        ok = r.status_code == 200 and body.get("ok") is True
        if job.name == "price_index":
            same = counts(res) == counts(first["price_index"])
            check(ok and same, f"price_index: a second run rebuilds the same index ({counts(res)})")
            continue
        busy = {k: v for k, v in counts(res).items() if v}
        check(ok and not busy, f"{job.name}: a second run succeeds and does nothing ({busy or 'all 0'})")

    # 4. The dispatcher.
    r = c.get("/api/me/purge-due", headers=AUTH)
    body = r.json()
    check(r.status_code == 200 and "failures" not in body, f"the dispatcher runs clean ({r.status_code})")
    check([x["job"] for x in body.get("jobs", [])] == [j.name for j in cron_jobs.JOBS]
          and all(x["ok"] for x in body["jobs"]), "and reports every job, in order")
    check(body.get("deleted") == 0, "the old flat keys are still there")

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: " + "; ".join(fails))
sys.exit(1 if fails else 0)
