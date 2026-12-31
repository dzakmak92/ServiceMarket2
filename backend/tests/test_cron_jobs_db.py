"""The nightly jobs called one by one against a real database (W2 ops).

Runs against a scratch database with every migration applied:
    DATABASE_URL=postgresql://... python backend/tests/test_cron_jobs_db.py

1. Every job in services/cron_jobs.JOBS has something due, seeded here, and
   runs alone through /api/cron/<job> with the shared secret: it answers 200
   with its report and its work counter is at least 1 (the price index
   writes at least one cell).
2. Each job is idempotent: a second run succeeds and finds nothing left to
   do (every work counter is 0; the price index rebuilds the same cells).
   The campaign tick sent exactly one e-mail over both runs: one
   `email_sent` row, one call to the (fake) mail provider.
3. The jobs touch only what is due: business A, whose deletion is due, is
   erased; business B, which asked for nothing, keeps its account, profile,
   its recent rate-limit row, its offer that is still valid, its invoice
   that is not yet due and the enquiry held during its trial; a demo of a
   prospect that became a customer is kept.
4. The dispatcher (/api/me/purge-due) runs them all and reports each.
5. Without the secret nothing runs.
6. /api/health lists no router module that failed to import.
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
SECRET = f"cron-local-only-{PID}"
os.environ.setdefault("JWT_SECRET", "cron-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ["PURGE_SECRET"] = SECRET
os.environ["FRONTEND_URL"] = "https://app.cron-local.test"
# Declined enquiries are deleted after 30 days in this test (production:
# unset, kept). No error-alert mail: the campaign tick's mail count below
# must stay the only one.
os.environ["DECLINED_ENQUIRY_RETENTION_DAYS"] = "30"
# Migration 105: campaign mail only from its own sender; objections erased
# after a grace period; prospects without an answer deleted after a while.
# The values are test values, not the owner's decisions (DEPLOY.md).
os.environ["CAMPAIGN_MAIL_FROM"] = "Kampagne <versand@cron-sender.example.com>"
os.environ["OBJECTION_GRACE_DAYS"] = "14"
os.environ["PROSPECT_RETENTION_DAYS"] = "365"
for k in ("REGISTER_MAX_PER_IP", "VERCEL", "TURNSTILE_SITE_KEY", "SUPABASE_URL",
          "SUPABASE_SERVICE_KEY", "RESEND_API_KEY", "SMTP_HOST", "MAIL_FROM", "ERROR_ALERT_EMAIL"):
    os.environ.pop(k, None)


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

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import cron_jobs, mailer  # noqa: E402

PW = "Sichergenug!23"
AUTH = {"Authorization": f"Bearer {SECRET}"}
JOB_KEY = "maler.decke"
LINE = [{"kind": "labor", "description": "Prüfung", "qty": 1, "unit": "Stk", "unit_price": 149.5}]
fails: list[str] = []

# Per job, the counters that say it did work. A second run must leave every
# one of them at 0; the first run must have at least one above 0. Anything
# else in a result (the number of active contracts, say) is a gauge.
WORK = {
    "erasure": ("deleted",),
    "campaign_tick": ("campaign_emails_sent",),
    "quote_expiry": ("quotes_expired",),
    "recurring_top_up": ("recurring.visits_created",),
    "overdue_marking": ("invoices_marked_overdue",),
    "security_traces": ("login_attempts_deleted",),
    "prospect_purge": ("prospect_demos_deleted", "prospect_builds_deleted"),
    "build_expiry": ("prospect_builds_expired",),
    "calculator_hits": ("calculator_hits_deleted",),
    "held_enquiries": ("held_enquiries_deleted",),
    "speed_to_lead": ("email_verification_tokens_deleted", "enquiry_confirmations_deleted"),
    "declined_enquiries": ("declined_enquiries_deleted",),
    "period_billing": ("period_drafts",),
    "maintenance_reminders": ("visit_notices",),
    "error_digest": ("error_events_deleted",),
    "objection_erasure": ("objections_erased",),
    "prospect_retention": ("prospects_retention_deleted",),
    "demo_build_queue": ("builds_skipped",),
}
GAUGES = {"recurring.contracts"}


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def login(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code < 400, r.text[:200]


def business(c, tag):
    email = f"cron-{tag}-{PID}@cron-local.example.com"
    c.cookies.clear()
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": "Inhaber Test",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    login(c, email)
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": "Inhaber Test", "company_name": f"Cron {tag.upper()} {PID}", "lang": "de",
        "trades": ["painting"]})
    assert r.status_code < 400, r.text[:200]
    row = c.portal.call(pg.fetchrow,
                        "select u.id::text as user_id, p.id::text as pro_id from users u "
                        "join pro_profiles p on p.user_id = u.id where u.email = $1", email)
    return {**dict(row), "email": email}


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


class FakeMail:
    """Stands in for the mail provider and records every send."""

    def __init__(self):
        self.sent: list[dict] = []

    async def send(self, **kw):
        return await self.send_status(**kw) == mailer.SENT

    async def send_status(self, **kw):
        self.sent.append(kw)
        return mailer.SENT


REAL_MAIL = (mailer.send, mailer.send_status, mailer.configured, mailer.idempotent)


def use_mail(fake):
    mailer.send, mailer.send_status = fake.send, fake.send_status
    mailer.configured = lambda: True
    mailer.idempotent = lambda: False


def no_mail():
    mailer.send, mailer.send_status, mailer.configured, mailer.idempotent = REAL_MAIL


def price_cells(q):
    return [dict(r) for r in q(pg.fetch,
                               "select job_key, rate_key, unit, country, region, period, n, businesses, "
                               "p25, median, p75 from price_index_cells "
                               "order by job_key, rate_key, region, period")]


with TestClient(entry.app) as c:
    q = c.portal.call
    check(set(WORK) | {"price_index"} == set(cron_jobs.BY_NAME),
          "every job has seeded work and a work counter in this test")

    # 6. Every router module imported.
    h = c.get("/api/health", headers=AUTH).json()
    check(h.get("failed_routers") == [] and "import_error" not in h,
          f"/api/health: no router module left out ({h.get('failed_routers')}, {h.get('import_error', 'ok')})")

    print("\n── seeding one due item per job ──")
    a = business(c, "a")      # asks for deletion
    b = business(c, "b")      # asked for nothing; keeps everything not due
    cc = business(c, "c")     # trial ended 40 days ago without a plan
    d = business(c, "d")      # price-index voter
    e = business(c, "e")      # price-index voter
    owner = business(c, "owner")
    q(pg.execute, "update users set role = 'admin' where id = $1::uuid", owner["user_id"])

    # erasure: A asks for deletion; its grace period is made to have expired.
    login(c, a["email"])
    r = c.delete("/api/me")
    check(r.status_code < 400, f"A asks for deletion ({r.status_code})")
    q(pg.execute, "update users set deletion_scheduled_for = now() - interval '1 day' "
      "where id = $1::uuid", a["user_id"])

    # price_index: B, D and E opt in, two accepted offers each (n = 6, 3 businesses).
    for who in (b, d, e):
        login(c, who["email"])
        r = c.put("/api/profile/pro/price-index", json={"opt_in": True})
        assert r.status_code == 200, r.text[:200]
        for _ in range(2):
            r = c.post("/api/estimate/quote", json={"job_key": JOB_KEY, "answers": {}})
            assert r.status_code == 201, r.text[:200]
            q(pg.execute, "update quotes set status = 'accepted', decided_at = now() where id = $1::uuid",
              r.json()["quotes"][0]["id"])

    # quote_expiry: B's sent offer past its validity; another still valid.
    login(c, b["email"])
    qids = []
    for _ in range(2):
        r = c.post("/api/estimate/quote", json={"job_key": JOB_KEY, "answers": {}})
        assert r.status_code == 201, r.text[:200]
        qids.append(r.json()["quotes"][0]["id"])
    stale_q, valid_q = qids
    q(pg.execute, "update quotes set status = 'sent', valid_until = current_date - 1 where id = $1::uuid", stale_q)
    q(pg.execute, "update quotes set status = 'sent', valid_until = current_date + 10 where id = $1::uuid", valid_q)

    # recurring_top_up: an active contract of B with no visits yet.
    r = c.post("/api/customers", json={
        "name": "Kundin Cron", "type": "private", "address": "Teststraße 1",
        "postal_code": "1010", "city": "Wien", "country": "AT", "force": True})
    assert r.status_code < 400, r.text[:200]
    cust = r.json().get("customer") or r.json()
    contract = q(pg.fetchval,
                 "insert into recurring_contracts (pro_id, customer_id, title, cadence, billing, starts_on) "
                 "values ($1::uuid, $2::uuid, 'Gartenpflege', 'monthly', 'per_visit', current_date) "
                 "returning id::text", b["pro_id"], cust["id"])

    # period_billing: B's contract billed by month since last month, so one
    # month is over and has no draft yet.
    monthly = q(pg.fetchval,
                "insert into recurring_contracts (pro_id, customer_id, title, cadence, billing, starts_on) "
                "values ($1::uuid, $2::uuid, 'Objektbetreuung', 'on_demand', 'monthly', "
                "(date_trunc('month', current_date) - interval '1 month')::date) returning id::text",
                b["pro_id"], cust["id"])
    q(pg.execute, "insert into billing_terms (recurring_contract_id, valid_from, billing, price_month) "
      "select id, starts_on, 'monthly', 80 from recurring_contracts where id = $1::uuid", monthly)

    # overdue_marking: B's issued invoice past its due date; another not yet due.
    r = c.patch("/api/profile/pro", json={"vat_id": "ATU12345678", "bank_iban": "AT611904300234573201"})
    assert r.status_code < 400, r.text[:200]
    invs = []
    for title in ("Wartung alt", "Wartung neu"):
        job = c.post("/api/jobs", json={"customer_id": cust["id"], "title": title}).json()
        dr = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
        c.put(f"/api/invoices/{dr['id']}/lines", json={"lines": LINE})
        r = c.post(f"/api/invoices/{dr['id']}/issue", json={"service_date_start": "2026-12-01"})
        assert r.status_code == 200 and r.json().get("invoice_number"), r.text[:200]
        invs.append(dr["id"])
    late_inv, fresh_inv = invs

    async def due_on(inv_id, days):
        # An issued invoice is immutable (migration 004's trigger); this
        # throwaway copy backdates one by switching triggers off for the
        # one statement, as an invoice issued weeks ago would be.
        async with pg.transaction() as con:
            await con.execute("set local session_replication_role = replica")
            await con.execute("update invoices set due_date = current_date + $2::int "
                              "where id = $1::uuid", inv_id, days)
    q(due_on, late_inv, -5)
    q(due_on, fresh_inv, 14)

    # security_traces: an old lockout counter.
    q(pg.execute, "insert into platform_settings (key, value, updated_at) values "
      "($1, $2::jsonb, now() - interval '3 days') on conflict (key) do nothing",
      f"login_attempt:cron-{PID}", json.dumps({"last": "2020-01-01T00:00:00+00:00", "n": 3}))

    # prospect_purge and build_expiry: an expired demo and an old finished
    # build; a build stuck "building" for a day; a customer's old demo (kept).
    p_old = q(pg.fetchval, "insert into prospects (source, name, category_key, city, country) "
              "values ('manual', $1, 'painting', 'Wien', 'AT') returning id::text", f"Altmaler {PID}")
    p_kept = q(pg.fetchval, "insert into prospects (source, name, category_key, city, country, status) "
               "values ('manual', $1, 'painting', 'Wien', 'AT', 'customer') returning id::text",
               f"Kundenmaler {PID}")
    for pid in (p_old, p_kept):
        q(pg.execute, "insert into prospect_demos (prospect_id, kind, title, html, delete_after) "
          "values ($1::uuid, 'site', 'Demo', '<p>x</p>', current_date - 1)", pid)
    q(pg.execute, "insert into prospect_builds (prospect_id, status, started_at, finished_at) "
      "values ($1::uuid, 'done', now() - interval '61 days', now() - interval '61 days')", p_old)
    stuck = q(pg.fetchval, "insert into prospect_builds (prospect_id, status, started_at) "
              "values ($1::uuid, 'building', now() - interval '1 day') returning id::text", p_old)

    # calculator_hits: B's old and fresh rate-limit rows.
    calc = q(pg.fetchval, "insert into website_calculators (pro_id, public_key) values "
             "($1::uuid, $2) returning id::text", b["pro_id"], f"cronkey{PID}".ljust(24, "x")[:24])
    q(pg.execute, "insert into calculator_hits (calculator_id, kind, ip_hash, created_at) values "
      "($1::uuid, 'estimate', 'old', now() - interval '5 days'), "
      "($1::uuid, 'estimate', 'new', now())", calc)

    # held_enquiries: C's trial ended 40 days ago, its enquiry is due; B's
    # held one (B is in its trial) is not.
    q(pg.execute, "update pro_profiles set trial_ends_at = now() - interval '40 days' where id = $1::uuid",
      cc["pro_id"])
    for who, sub in ((cc, "c"), (b, "b")):
        q(pg.execute, "insert into held_enquiries (pro_id, submission_id, reference, kind, reason, lead, received_at) "
          "values ($1::uuid, $2, $3, 'website_contact', 'no_plan', '{}'::jsonb, now() - interval '40 days')",
          who["pro_id"], f"cronheld{sub}{PID}".ljust(20, "x"), f"H-{sub}")

    # speed_to_lead: B's spent token of ten days ago and an enquirer-mail
    # counter of five days ago are due; a fresh token and counter are not.
    q(pg.execute, "insert into email_verification_tokens (user_id, email, token_hash, expires_at, used_at) values "
      "($1::uuid, 'x@cron.example.com', $2, now() - interval '9 days', now() - interval '10 days'), "
      "($1::uuid, 'x@cron.example.com', $3, now() + interval '1 day', null)",
      b["user_id"], f"crontokold{PID}", f"crontoknew{PID}")
    q(pg.execute, "insert into enquiry_confirmations (pro_id, recipient_hash, created_at) values "
      "($1::uuid, $2, now() - interval '5 days'), ($1::uuid, $3, now())",
      b["pro_id"], f"cronrcpold{PID}", f"cronrcpnew{PID}")

    # declined_enquiries: B declined a phone enquiry 40 days ago (due) and
    # another five days ago (kept).
    login(c, b["email"])
    declined = []
    for title, days in (("Anfrage alt", 40), ("Anfrage neu", 5)):
        r = c.post("/api/jobs/from-lead", json={"title": title, "source": "phone",
                                                 "customer": {"name": f"Frau {title}"}})
        assert r.status_code == 201, r.text[:200]
        jid = str(r.json()["job"]["id"])
        r = c.post(f"/api/jobs/{jid}/decline", json={"reason": "kein Interesse"})
        assert r.status_code == 200, r.text[:200]
        q(pg.execute, "update jobs set lead_declined_at = now() - make_interval(days => $2) "
          "where id = $1::uuid", jid, days)
        declined.append(jid)
    old_declined, new_declined = declined

    # error_digest: an error not seen for 100 days (due) and a fresh one.
    q(pg.execute, "insert into error_events (fingerprint, source, exc_type, route, last_seen, first_seen) "
      "values ($1, 'backend', 'OldError', '/api/x', now() - interval '100 days', now() - interval '100 days'), "
      "($2, 'backend', 'NewError', '/api/y', now(), now())", f"cronold{PID}", f"cronnew{PID}")

    # campaign_tick: a running campaign with an e-mail step due today to a
    # business that consented, e-mail switched on, a fake mail provider.
    login(c, owner["email"])
    form_mail = f"chef-{PID}@cron-prospect.example.com"
    p_mail = q(pg.fetchval,
               "insert into prospects (source, name, category_key, street, postal_code, city, country, email, "
               "consent_email_at, email_consent_address, emails, email_optin_confirmed_at) values ('manual', $1, "
               "'painting', 'Hauptstraße 1', '1100', 'Wien', 'AT', $2::text, now(), $2::text, array[$2::text], now()) "
               "returning id::text",
               f"Malerei Kampagne {PID}", form_mail)
    q(pg.execute, "insert into prospect_demos (prospect_id, kind, title, html) values ($1::uuid, 'site', 'Demo', $2)",
      p_mail, "<!DOCTYPE html><html><body><h1>Demo</h1></body></html>")
    # demo_build_queue: a queued preview for a business that has one by now
    # is closed as skipped (no builder is set up here, so none starts).
    q(pg.execute, "insert into prospect_build_queue (prospect_id) values ($1::uuid)", p_mail)
    # objection_erasure: a business that objected and whose grace period
    # is over; one whose period runs on stays.
    p_obj = q(pg.fetchval,
              "insert into prospects (source, name, category_key, city, country, do_not_contact, status, "
              "objection_erase_after) values ('manual', $1, 'painting', 'Wien', 'AT', true, 'do_not_contact', "
              "now() - interval '1 hour') returning id::text", f"Widerspruch Alt {PID}")
    p_obj_wait = q(pg.fetchval,
                   "insert into prospects (source, name, category_key, city, country, do_not_contact, status, "
                   "objection_erase_after) values ('manual', $1, 'painting', 'Wien', 'AT', true, 'do_not_contact', "
                   "now() + interval '3 days') returning id::text", f"Widerspruch Neu {PID}")
    # prospect_retention: never answered, no consent, last touched long ago;
    # one with a call-back on record stays however old.
    p_stale = q(pg.fetchval,
                "insert into prospects (source, name, category_key, city, country, created_at, last_activity_at) "
                "values ('manual', $1, 'painting', 'Wien', 'AT', now() - interval '400 days', "
                "now() - interval '400 days') returning id::text", f"Alt ohne Antwort {PID}")
    p_replied = q(pg.fetchval,
                  "insert into prospects (source, name, category_key, city, country, status, created_at, "
                  "last_activity_at) values ('manual', $1, 'painting', 'Wien', 'AT', 'replied', "
                  "now() - interval '400 days', now() - interval '400 days') returning id::text",
                  f"Alt mit Antwort {PID}")
    r = c.put("/api/campaigns/settings", json={
        "sender_name": "Max Muster", "sender_company": "Muster Web", "sender_address": "Musterweg 1\n1010 Wien",
        "sender_email": f"absender-{PID}@cron-sender.example.com", "sender_phone": "+43 1 000"})
    check(r.status_code == 200, f"campaign sender saved ({r.status_code} {r.text[:120]})")
    r = c.post("/api/campaigns", json={"name": f"Cron {PID}", "country": "AT", "prospect_ids": [p_mail]})
    check(r.status_code == 201, f"campaign created ({r.status_code} {r.text[:120]})")
    cid = r.json()["campaign"]["id"]
    steps = [{"day_offset": s["day_offset"], "channel": s["channel"], "template_id": s["template_id"],
              "audience": s["audience"], "send_time": str(s["send_time"])[:5], "enabled": s["enabled"]}
             for s in r.json()["steps"]]
    tpl = q(pg.fetchval, "select id::text from campaign_templates where std_key = 'email_first'")
    steps.insert(1, {"day_offset": 0, "channel": "email", "template_id": tpl, "audience": "all",
                     "send_time": "00:00", "enabled": True})
    r = c.put(f"/api/campaigns/{cid}/steps", json={"steps": steps})
    check(r.status_code == 200, f"an e-mail step due today ({r.status_code} {r.text[:120]})")
    r = c.post(f"/api/campaigns/{cid}/start", json={})
    check(r.status_code == 200, f"campaign started ({r.status_code} {r.text[:120]})")
    r = c.put("/api/campaigns/settings", json={"email_enabled": True})
    check(r.status_code == 200 and r.json()["email_enabled"] is True, "campaign e-mail switched on")
    c.cookies.clear()
    fake = FakeMail()
    use_mail(fake)

    def emails_sent():
        return q(pg.fetchval, "select count(*) from campaign_events where kind = 'email_sent' "
                 "and campaign_id = $1::uuid", cid)

    try:
        # 5. No secret, nothing runs.
        print("\n── without the secret ──")
        for path in ("/api/cron/erasure", "/api/cron/campaign_tick", "/api/me/purge-due"):
            check(c.get(path).status_code == 403, f"{path} refuses without the secret")
        check(c.get("/api/cron/erasure", headers={"x-purge-secret": "\u00e4".encode("latin-1")}).status_code == 403,
              "a non-ASCII secret is a 403, not a 500")
        check(q(pg.fetchval, "select deleted_at is null from users where id = $1::uuid", a["user_id"]),
              "nothing was erased by the refused calls")
        check(emails_sent() == 0 and not fake.sent, "and nothing was sent")

        # 1. Every job alone, each with work to do.
        print("\n── first run: every job alone does its work ──")
        first: dict[str, dict] = {}
        for job in cron_jobs.JOBS:
            r = c.get(f"/api/cron/{job.name}", headers=AUTH)
            body = r.json()
            first[job.name] = body.get("result") or {}
            check(r.status_code == 200 and body.get("ok") is True and body.get("job") == job.name,
                  f"{job.name} runs alone ({r.status_code} {body.get('error', '')})")
            if job.name == "price_index":
                n = counts(first[job.name])
                check(n.get("price_index_samples", 0) >= 6 and n.get("price_index_cells", 0) >= 1,
                      f"price_index: builds cells from the accepted offers ({n})")
            else:
                done = {k: counts(first[job.name]).get(k, 0) for k in WORK[job.name]}
                check(all(v >= 1 for v in done.values()), f"{job.name}: the first run did its work ({done})")
        cells = price_cells(q)

        # 3. Only what was due.
        print("\n── only what was due ──")
        made = q(pg.fetch, "select i.status::text as status, i.invoice_number from billing_periods p "
                 "join invoices i on i.id = p.invoice_id where p.recurring_contract_id = $1::uuid", monthly)
        check([(x["status"], x["invoice_number"]) for x in made] == [("draft", None)],
              f"period_billing: one draft for the month that is over, not issued ({[dict(x) for x in made]})")
        check(a["user_id"] in first["erasure"].get("user_ids", [])
              and b["user_id"] not in first["erasure"].get("user_ids", []), "erasure: A, not B")
        check(q(pg.fetchval, "select deleted_at is not null from users where id = $1::uuid", a["user_id"]),
              "A's account row is marked deleted")
        check(q(pg.fetchval, "select deleted_at is null from users where id = $1::uuid", b["user_id"]),
              "B's account is untouched")
        check(q(pg.fetchval, "select business_name from pro_profiles where id = $1::uuid", b["pro_id"])
              == f"Cron B {PID}", "B's business profile is untouched")
        st = {x["id"]: x["status"] for x in q(pg.fetch, "select id::text, status::text from quotes "
                                                         "where id = any($1::uuid[])", [stale_q, valid_q])}
        check(st == {stale_q: "expired", valid_q: "sent"}, f"quote_expiry: only the stale offer ({st})")
        visits = q(pg.fetchval, "select count(*) from jobs where recurring_contract_id = $1::uuid", contract)
        check(visits >= 1, f"recurring_top_up: the contract has its visits ({visits})")
        ps = {x["id"]: x["payment_state"] for x in q(pg.fetch, "select id::text, payment_state::text from invoices "
                                                               "where id = any($1::uuid[])", [late_inv, fresh_inv])}
        check(ps == {late_inv: "overdue", fresh_inv: "unpaid"}, f"overdue_marking: only the late invoice ({ps})")
        check(q(pg.fetchval, "select count(*) from prospect_demos where prospect_id = $1::uuid", p_kept) == 1
              and q(pg.fetchval, "select count(*) from prospect_demos where prospect_id = $1::uuid", p_old) == 0,
              "prospect_purge: the expired demo goes, a customer's demo stays")
        check(q(pg.fetchval, "select status from prospect_builds where id = $1::uuid", stuck) == "failed",
              "build_expiry: the stuck build is closed (and not purged: it is a day old)")
        check(q(pg.fetchval, "select count(*) from calculator_hits where calculator_id = $1::uuid "
                "and ip_hash = 'new'", calc) == 1, "calculator_hits: B's recent rate-limit row stays")
        held = {x["pro_id"]: x["n"] for x in q(pg.fetch, "select pro_id::text, count(*) as n from held_enquiries "
                                                         "where pro_id = any($1::uuid[]) group by 1",
                                               [b["pro_id"], cc["pro_id"]])}
        check(held == {b["pro_id"]: 1}, f"held_enquiries: C's goes, B's (in its trial) stays ({held})")
        left = {x["id"] for x in q(pg.fetch, "select id::text from jobs where id = any($1::uuid[])",
                                   [old_declined, new_declined])}
        check(left == {new_declined}, f"declined_enquiries: the one declined 40 days ago goes ({left})")
        errs = {x["exc_type"] for x in q(pg.fetch, "select exc_type from error_events "
                                                  "where fingerprint = any($1::text[])",
                                         [f"cronold{PID}", f"cronnew{PID}"])}
        check(errs == {"NewError"}, f"error_digest: the error unseen for 100 days goes ({errs})")
        check(first["error_digest"].get("error_alerts") == "off",
              "error_digest: no ERROR_ALERT_EMAIL, no mail")
        check(emails_sent() == 1 and len(fake.sent) == 1 and fake.sent[0].get("to") == form_mail,
              f"campaign_tick: one e-mail to the consented address ({emails_sent()} rows, {len(fake.sent)} sends)")
        gone = {x: q(pg.fetchval, "select count(*) from prospects where id = $1::uuid", x)
                for x in (p_obj, p_obj_wait, p_stale, p_replied)}
        check(gone == {p_obj: 0, p_obj_wait: 1, p_stale: 0, p_replied: 1},
              f"objection_erasure and prospect_retention: only what was due ({gone})")
        check(q(pg.fetchval, "select status from prospect_build_queue where prospect_id = $1::uuid", p_mail)
              == "skipped", "demo_build_queue: the entry that needs no build is closed")

        # 2. A second run of each finds nothing left to do.
        print("\n── second run: nothing left to do ──")
        for job in cron_jobs.JOBS:
            r = c.post(f"/api/cron/{job.name}", headers={"x-purge-secret": SECRET})
            body = r.json()
            res = body.get("result") or {}
            ok = r.status_code == 200 and body.get("ok") is True
            if job.name == "price_index":
                same = counts(res) == counts(first["price_index"]) and price_cells(q) == cells
                check(ok and same, f"price_index: a second run rebuilds the same {len(cells)} cells ({counts(res)})")
                continue
            busy = {k: v for k, v in counts(res).items() if v and k not in GAUGES}
            check(ok and not busy, f"{job.name}: a second run succeeds and does nothing ({busy or 'all 0'})")
        check(emails_sent() == 1 and len(fake.sent) == 1,
              f"campaign_tick: still exactly one e-mail ({emails_sent()} rows, {len(fake.sent)} sends)")
    finally:
        no_mail()

    # 4. The dispatcher.
    print("\n── the dispatcher ──")
    r = c.get("/api/me/purge-due", headers=AUTH)
    body = r.json()
    check(r.status_code == 200 and "failures" not in body, f"the dispatcher runs clean ({r.status_code})")
    check([x["job"] for x in body.get("jobs", [])] == [j.name for j in cron_jobs.JOBS]
          and all(x["ok"] for x in body["jobs"]), "and reports every job, in order")
    check(body.get("deleted") == 0, "the old flat keys are still there")
    check(emails_sent() == 1, "and sends nothing more")

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: " + "; ".join(fails))
sys.exit(1 if fails else 0)
