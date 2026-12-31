"""Admin → Einrichtung against a database (B4-SETUP, migration 112).

Runs against a scratch database with every migration applied:
    DATABASE_URL=postgresql://... python backend/tests/test_setup_check_db.py

1. Runs are recorded: a good one, a failed one (error scrubbed, the last
   good run kept), through the endpoint and through the dispatcher.
2. A call refused for a missing or wrong secret shows on its job; hundreds
   of them, and calls of invented names, add no row.
3. The admin's page: late, never, waiting, unscheduled; admin only.
4. The checks write one audit row each with their outcome, and stop after
   five in a row.
5. No secret value in any answer, any row of cron_job_runs or admin_audit.
6. Before migration 112: the page still answers, jobs still run.
"""
from __future__ import annotations

import asyncio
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
ADMIN = f"b4s-admin-{PID}@setup-local.example.com"
TENANT = f"b4s-tenant-{PID}@setup-local.example.com"
SECRET = f"purge-geheim-{PID}-w3rt9x"
SERVICE = f"service-geheim-{PID}-w3rt9x"
os.environ["JWT_SECRET"] = f"jwt-geheim-{PID}-w3rt9x"
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ["ADMIN_EMAILS"] = ADMIN
os.environ["REGISTER_MAX_PER_IP"] = "0"
for k in ("PURGE_SECRET", "CRON_SECRET", "RESEND_API_KEY", "SMTP_HOST", "SUPABASE_URL",
          "SUPABASE_SERVICE_KEY", "ADMIN_MFA_REQUIRED", "VERCEL", "ERROR_ALERT_EMAIL"):
    os.environ.pop(k, None)

from fastapi.testclient import TestClient  # noqa: E402


async def _search_path():
    """See test_cron_jobs_db: a database made from a template loses it."""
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

from db import pg  # noqa: E402
from services import cron_jobs, cron_runs, mailer, storage  # noqa: E402

PW = "Sichergenug!23"
fails: list[str] = []
seen: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def main() -> int:
    with TestClient(entry.app) as c:
        run = c.portal.call

        def q(sql, *a):
            return [dict(r) for r in run(lambda: pg.fetch(sql, *a))]

        def ex(sql, *a):
            return run(lambda: pg.execute(sql, *a))

        def session(email):
            c.cookies.clear()
            c.post("/api/auth/register", json={"email": email, "password": PW, "name": "Setup Test",
                                               "accepted_terms": True, "accepted_privacy": True})
            ex("update users set is_email_verified = true where email = $1", email)
            r = c.post("/api/auth/login", json={"email": email, "password": PW})
            assert r.status_code == 200, r.text

        def page():
            r = c.get("/api/admin/setup")
            seen.append(r.text)
            assert r.status_code == 200, r.text
            return r.json()

        def job(name, body=None):
            return next(j for j in (body or page())["jobs"]["items"] if j["job"] == name)

        def call(name, secret=None):
            r = c.get(f"/api/cron/{name}", headers={"Authorization": f"Bearer {secret}"} if secret else {})
            seen.append(r.text)
            return r.status_code

        real = dict(cron_jobs.BY_NAME)

        def fake(name, fn):
            cron_jobs.BY_NAME[name] = cron_jobs.Job(name, fn, 5.0, "")

        async def fine(_b):
            return {}

        async def boom(_b):
            raise RuntimeError(f"kaputt fuer maria@example.com mit {SERVICE}")

        print("── the table ──")
        check(q("select relrowsecurity as r from pg_class where relname = 'cron_job_runs'")[0]["r"], "RLS on")
        check(not q("select 1 from information_schema.role_table_grants where table_name = 'cron_job_runs' "
                    "and grantee in ('anon', 'authenticated')"), "nothing for anon / authenticated")
        sql = (ROOT / "db/migrations/112_cron_job_runs.sql").read_text(encoding="utf-8")
        before = q("select * from cron_job_runs")
        ex(sql)
        check(q("select * from cron_job_runs") == before, "a second run of the migration changes nothing")

        print("── who may look ──")
        session(TENANT)
        check(c.get("/api/admin/setup").status_code == 403, "a business gets 403")
        check(c.post("/api/admin/setup/test-mail").status_code == 403, "also for the checks")
        session(ADMIN)

        print("── refused calls ──")
        check(call("erasure") == 503, "without PURGE_SECRET: 503 as before")
        b = page()
        j = job("erasure", b)
        check(j["refused_reason"] == "not_configured" and j["refused_at"], "and it shows on the job")
        check(j["state"] == "waiting", f"the recording is new, so not yet late ({j['state']})")
        check(b["missing_required"] >= 4, f"missing settings are counted ({b['missing_required']})")
        os.environ["PURGE_SECRET"] = SECRET
        for i in range(300):
            call("quote_expiry", None if i % 2 else f"falsch-{i}")
            if i % 10 == 0:
                cron_runs.reset_state()      # as if from many instances
                call(f"erfunden-{i}")
        n = q("select count(*)::int as n from cron_job_runs")[0]["n"]
        check(n == 3, f"300 anonymous calls: one row per known job called, none for invented names ({n})")
        check(job("quote_expiry")["refused_reason"] in ("no_secret", "wrong_secret"), "the reason is kept")
        cron_runs.reset_state()

        print("── runs ──")
        fake("quote_expiry", fine)
        check(call("quote_expiry", SECRET) == 200, "a good run")
        j = job("quote_expiry")
        check(j["state"] == "ok" and j["last_ok_at"] and not j["last_error"], f"recorded as ok ({j['state']})")
        check(j["refused_at"] is None, "an older refusal is no longer shown")
        good = j["last_ok_at"]
        os.environ["SUPABASE_SERVICE_KEY"] = SERVICE
        fake("quote_expiry", boom)
        check(cron_jobs.BY_NAME["quote_expiry"].run is boom, "now it fails")
        run(lambda: cron_jobs.run_job("quote_expiry"))
        j = job("quote_expiry")
        check(j["state"] == "failed" and j["last_ok_at"] == good, "failed, the last good run is kept")
        check("kaputt" in j["last_error"] and "maria@" not in j["last_error"], f"the error is scrubbed ({j['last_error']})")
        fake("campaign_tick", boom)
        run(lambda: cron_jobs.run_job("campaign_tick"))
        j = job("campaign_tick")
        check(j["state"] == "unscheduled", "a job that is not scheduled is never a problem")

        print("── late and never ──")
        ex("update cron_job_runs set last_ok = true, last_error = null, last_ok_at = now() - interval '27 hours', "
           "last_run_at = now() - interval '27 hours' where job = 'quote_expiry'")
        base = page()["jobs"]["problems"]
        check(job("quote_expiry")["state"] == "late", "27 hours without success: late")
        ex("update cron_job_runs set created_at = now() - interval '27 hours' where job = '_since'")
        b = page()
        check(job("price_index", b)["state"] == "never", "no run in 27 hours of recording: not running")
        scheduled = len(cron_jobs.JOBS) - len(cron_jobs.UNSCHEDULED)
        check(b["jobs"]["problems"] == scheduled and base == 1,
              f"every scheduled job counts, the others do not ({b['jobs']['problems']}, {base})")
        cron_jobs.BY_NAME.clear()
        cron_jobs.BY_NAME.update(real)
        jobs_real, cron_jobs.JOBS = cron_jobs.JOBS, tuple(
            cron_jobs.Job(x.name, fine, 5.0, "") for x in cron_jobs.JOBS)
        cron_jobs.BY_NAME.update({x.name: x for x in cron_jobs.JOBS})
        r = c.get("/api/me/purge-due", headers={"x-purge-secret": SECRET})
        check(r.status_code == 200 and page()["jobs"]["problems"] == 0, "the dispatcher's runs count too")
        cron_jobs.JOBS = jobs_real
        cron_jobs.BY_NAME.update(real)

        print("── the checks ──")
        sent, files = [], {}

        async def deliver(**kw):
            sent.append(kw["to"])
            return mailer.Result(mailer.SENT, provider="resend", provider_id="1")

        async def upload(bucket, key, data, **_kw):
            files[key] = data

        async def download(bucket, key):
            raise storage.StorageError(f"download failed (403) {SERVICE}")

        async def delete(bucket, key):
            return files.pop(key, None) is not None
        os.environ["SUPABASE_URL"] = "https://x.example.invalid"
        saved = (mailer.deliver, storage.upload, storage.download, storage.delete)
        mailer.deliver, storage.upload, storage.download, storage.delete = deliver, upload, download, delete
        codes = []
        for _ in range(6):
            r = c.post("/api/admin/setup/test-mail", json={"to": "fremd@example.com"})
            codes.append(r.status_code)
            seen.append(r.text)
        check(codes == [200] * 5 + [429], f"five test mails, then a pause ({codes})")
        check(sent == [ADMIN] * 5, "only to the admin's own address")
        r = c.post("/api/admin/setup/test-storage")
        seen.append(r.text)
        check(r.status_code == 200 and r.json()["step"] == "read" and r.json()["cleaned"] and not files,
              f"storage: the failing step is named, the test file is gone ({r.text})")
        mailer.deliver, storage.upload, storage.download, storage.delete = saved
        rows = q("select action, target_type, details::text as d from admin_audit where action like 'setup.%' order by id")
        check([x["action"] for x in rows] == ["setup.test_mail"] * 5 + ["setup.test_storage"], "one audit row each")
        check(json.loads(rows[0]["d"])["note"] == {"status": "sent"}
              and json.loads(rows[-1]["d"])["note"] == {"status": "failed", "step": "read"},
              f"with the outcome ({rows[-1]['d']})")
        check(all("fremd" not in x["d"] and "@" not in x["d"] for x in rows), "without an address")

        print("── no secrets ──")
        dump = "\n".join(seen) + json.dumps(
            q("select * from cron_job_runs") + q("select * from admin_audit"), default=str)
        check("w3rt9x" not in dump and "geheim" not in dump, "no secret value in any answer or row")

        print("── before migration 112 ──")
        ex("alter table cron_job_runs rename to cron_job_runs_away")
        b = page()
        check(b["jobs"]["ready"] is False and b["jobs"]["problems"] == 0 and b["groups"], "the page answers and says so")
        fake("quote_expiry", fine)
        check(call("quote_expiry", SECRET) == 200, "jobs still run")
        check(call("quote_expiry") == 403, "refusals still answer 403")
        cron_jobs.BY_NAME.update(real)
        ex("alter table cron_job_runs_away rename to cron_job_runs")
    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    for f in fails:
        print("  ·", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
