"""Outreach hardening (go-live Wave 2, migration 105) through the real
routes and a real database.

Pinned here: the campaign sender (unset: the e-mail switch cannot be turned
on and nothing goes out); double opt-in (a single-use, expiring link, stored
hashed, only for the address the consent is for; campaign e-mail only to
confirmed addresses); the hourly tick sends each step once; an objection
blocks at once and erases after OBJECTION_GRACE_DAYS, or flags an account or
customer for the owner; the retention dry run and the real run; the bulk
preview queue keeps to the monthly build budget and can be cancelled; every
owner route is admin only, and one campaign's queue is not reached through
another. Needs a scratch database with all migrations:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_outreach_db.py
"""
from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "outreach-local-only-not-a-secret")
for k in ("TURNSTILE_SITE_KEY", "RESEND_API_KEY", "SMTP_HOST", "MAIL_FROM", "CAMPAIGN_MAIL_FROM",
          "OBJECTION_GRACE_DAYS", "PROSPECT_RETENTION_DAYS", "SITE_BUILDER_BUDGET_USD"):
    os.environ.pop(k, None)
os.environ["FRONTEND_URL"] = "https://app.outreach.test"
CAMPAIGN_FROM = "versand@kampagne-local.example.com"

from fastapi.testclient import TestClient  # noqa: E402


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

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from routes import campaign_routes as cr  # noqa: E402
from routes import outreach_routes as orr  # noqa: E402
from services import mailer, site_builder, site_builder_chat  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


PID = os.getpid()
PW = "Sichergenug!23"
API = "/api/campaigns"
OPEN = "/api/campaign-open"
OUT = "/api/outreach"
SENDER_MAIL = f"absender-{PID}@absender-local.example.com"


class FakeMail:
    def __init__(self, status=None):
        self.sent, self.status = [], status or mailer.SENT

    async def send(self, **kw):
        return await self.send_status(**kw) == mailer.SENT

    async def send_status(self, **kw):
        await asyncio.sleep(0.05)
        self.sent.append(kw)
        return self.status


REAL = (mailer.send, mailer.send_status, mailer.configured)


def use_mail(fake):
    mailer.send, mailer.send_status = fake.send, fake.send_status
    mailer.configured = lambda: True


def no_mail():
    mailer.send, mailer.send_status, mailer.configured = REAL


def token_of(mail) -> str:
    return re.search(r"/einwilligung/([A-Za-z0-9_-]+)", mail["text"]).group(1)


def signup(c, tag):
    email = f"or-{tag}-{PID}@outreach-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"Betrieb {tag}",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    login(c, email)
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": f"Betrieb {tag}", "company_name": f"Betrieb {tag}", "lang": "de",
        "trades": ["painting"]})
    assert r.status_code < 400, r.text[:200]
    return email


def login(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code < 400, r.text[:200]


with TestClient(entry.app) as c:
    def q(sql, *a):
        return c.portal.call(pg.fetch, sql, *a)

    def q1(sql, *a):
        return c.portal.call(pg.fetchrow, sql, *a)

    def qv(sql, *a):
        return c.portal.call(pg.fetchval, sql, *a)

    def ex(sql, *a):
        return c.portal.call(pg.execute, sql, *a)

    def prospect(name, phone, email=None, demo=True):
        pid = qv("insert into prospects (source, name, category_key, street, postal_code, city, country, phone, email) "
                 "values ('manual', $1, 'painting', 'Hauptstraße 1', '1100', 'Wien', 'AT', $2, $3::text) "
                 "returning id::text", name, phone, email)
        if demo:
            ex("insert into prospect_demos (prospect_id, kind, title, html) values ($1::uuid, 'site', 'Demo', $2)",
               pid, "<!DOCTYPE html><html><body><h1>Demo</h1></body></html>")
        return pid

    def rec_of(d, pid):
        return next(r for r in d["recipients"] if r["prospect_id"] == pid)

    def campaign(name, pids, email_step=True):
        r = c.post(API, json={"name": f"{name} {PID}", "country": "AT", "prospect_ids": pids})
        assert r.status_code == 201, r.text[:200]
        cid = r.json()["campaign"]["id"]
        if email_step:
            steps = [{"day_offset": s["day_offset"], "channel": s["channel"], "template_id": s["template_id"],
                      "audience": s["audience"], "send_time": str(s["send_time"])[:5], "enabled": s["enabled"]}
                     for s in r.json()["steps"]]
            tpl = qv("select id::text from campaign_templates where std_key = 'email_first'")
            steps.insert(1, {"day_offset": 0, "channel": "email", "template_id": tpl, "audience": "all",
                             "send_time": "00:00", "enabled": True})
            assert c.put(f"{API}/{cid}/steps", json={"steps": steps}).status_code == 200
        r = c.post(f"{API}/{cid}/start", json={})
        assert r.status_code == 200, r.text[:200]
        return cid, r.json()

    print("\n── accounts ──")
    betrieb = signup(c, "betrieb")
    owner = signup(c, "owner")
    ex("update users set role = 'admin' where email = $1", owner)
    login(c, owner)
    r = c.put(f"{API}/settings", json={"sender_name": "Max Muster", "sender_company": "Muster Web",
                                       "sender_address": "Musterweg 1\n1010 Wien", "sender_email": SENDER_MAIL,
                                       "sender_phone": "+43 1 000"})
    assert r.status_code == 200, r.text[:200]

    print("\n── campaign sender unset: no campaign e-mail ──")
    s = c.get(f"{API}/settings").json()
    check(s["campaign_sender"] is None and "CAMPAIGN_MAIL_FROM" in (s["email_block_reason"] or ""),
          f"the settings say why e-mail cannot be switched on ({s.get('email_block_reason')})")
    r = c.put(f"{API}/settings", json={"email_enabled": True})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "no_campaign_sender",
          f"switching it on is refused without the campaign sender ({r.status_code})")
    check(qv("select email_enabled from campaign_settings where id = 1") is False, "and the switch stays off")
    st = c.get(f"{OUT}/status").json()
    check(st["campaign_sender"] is None and st["objection_grace_days"] is None
          and st["retention"]["enabled"] is False, f"the outreach status shows the open decisions ({st})")

    pa = prospect(f"Malerei Alpha {PID}", "+43 1 555 1101", f"alpha-{PID}@alpha-local.example.com")
    pb = prospect(f"Malerei Beta {PID}", "+43 1 555 1102", f"beta-{PID}@beta-local.example.com")
    pc = prospect(f"Malerei Gamma {PID}", "+43 1 555 1103", f"gamma-{PID}@gamma-local.example.com")
    cid, d = campaign("Optin", [pa, pb, pc])
    ra, rb, rc = rec_of(d, pa), rec_of(d, pb), rec_of(d, pc)
    form_mail = f"chef-{PID}@alpha-neu-local.example.com"

    # A consent given while campaign e-mail is off is recorded, pending.
    c.cookies.clear()
    fake = FakeMail()
    use_mail(fake)
    try:
        r = c.post(f"{OPEN}/{ra['code']}/callback",
                   json={"name": "Anna Alpha", "phone": "0664 1234567", "email": form_mail,
                         "consent_email": True, "consent_wording_version": "v2"})
    finally:
        no_mail()
    check(r.status_code == 200 and r.json()["optin_mail"] is False, f"call-back with consent ({r.text[:120]})")
    check(not any(m["to"] == form_mail for m in fake.sent), "no confirmation mail while campaign e-mail is off")
    o = q1("select * from prospect_email_optins where prospect_id = $1::uuid", pa)
    check(o and o["source"] == "campaign_form" and o["wording_version"] == "v2" and o["wording"]
          and o["requested_ip_hash"] and o["mail_sent_at"] is None and o["confirmed_at"] is None,
          "the pending consent keeps its wording version, the words and a hashed IP")
    check(qv("select email_optin_confirmed_at from prospects where id = $1::uuid", pa) is None, "not confirmed")

    # Forced on in the database (a switch left on, the variable removed later).
    ex("update campaign_settings set email_enabled = true where id = 1")
    fake = FakeMail()
    use_mail(fake)
    try:
        res = c.portal.call(cr.tick)
    finally:
        no_mail()
    check(res["sent"] == 0 and res.get("campaign_sender") is False and not fake.sent,
          f"a switch on without the campaign sender sends nothing ({res})")
    ex("update campaign_settings set email_enabled = false where id = 1")

    print("\n── campaign sender set: double opt-in ──")
    os.environ["CAMPAIGN_MAIL_FROM"] = f"Kampagne <{CAMPAIGN_FROM}>"
    login(c, owner)
    r = c.put(f"{API}/settings", json={"email_enabled": True})
    check(r.status_code == 200 and r.json()["email_enabled"] is True, f"now it can be switched on ({r.status_code})")
    fake = FakeMail()
    use_mail(fake)
    try:
        res = c.portal.call(cr.tick)
        check(res["sent"] == 0 and not fake.sent, f"no campaign mail to an unconfirmed address ({res})")
        dd = c.get(f"{API}/{cid}").json()
        steps = rec_of(dd, pa)["steps"]
        check(any(v.get("reason") == "optin_pending" for v in steps.values()),
              "the file says the e-mail waits for the confirmation")
        check((rec_of(dd, pa).get("optin") or {}).get("source") == "campaign_form", "and shows the opt-in")
        r = c.post(f"{OUT}/prospects/{pa}/optin-mail")
    finally:
        no_mail()
    check(r.status_code == 200 and r.json()["ok"] is True and len(fake.sent) == 1,
          f"the owner sends the confirmation link ({r.status_code} {r.text[:120]})")
    m = fake.sent[0] if fake.sent else {}
    check(m.get("to") == form_mail and m.get("sender") == CAMPAIGN_FROM and m.get("reply_to") == SENDER_MAIL,
          f"to that exact address, from the campaign sender, Reply-To the owner ({m.get('to')}, {m.get('sender')})")
    check((m.get("headers") or {}).get("List-Unsubscribe", "").endswith("/stop>"),
          "with List-Unsubscribe pointing at the objection link")
    tok_a = token_of(m)
    o = q1("select token_hash, expires_at, mail_sent_at from prospect_email_optins where prospect_id = $1::uuid "
           "and superseded_at is null", pa)
    check(o["token_hash"] == hashlib.sha256(tok_a.encode()).hexdigest() and tok_a not in json.dumps(dict(o), default=str),
          "only the hash of the link is stored")
    check(o["expires_at"] is not None and o["mail_sent_at"] is not None, "with its expiry")
    r = c.post(f"{OUT}/prospects/{pa}/optin-mail")
    check(r.status_code == 409 and r.json()["detail"]["code"] == "no_mailer",
          f"without a mail provider the owner is told so ({r.status_code} {r.text[:80]})")
    use_mail(fake)
    try:
        r = c.post(f"{OUT}/prospects/{pa}/optin-mail")
    finally:
        no_mail()
    check(r.status_code == 409 and r.json()["detail"]["code"] == "optin_recent" and len(fake.sent) == 1,
          f"no second link right after ({r.status_code})")

    c.cookies.clear()
    r = c.get(f"{OPEN}/optin/{tok_a}")
    check(r.status_code == 200 and r.json()["state"] == "pending" and r.json()["address"] == form_mail,
          "the page shows the address before confirming")
    check(c.get(f"{OPEN}/optin/{'x' * 43}").json()["state"] == "invalid", "an unknown link is invalid")
    r = c.post(f"{OPEN}/optin/{tok_a}", json={"confirm": True})
    check(r.status_code == 200 and r.json()["state"] == "confirmed", f"confirmed ({r.status_code} {r.text[:100]})")
    r = c.post(f"{OPEN}/optin/{tok_a}", json={"confirm": True})
    check(r.status_code == 404 and r.json()["state"] == "invalid", f"single use: a second click is invalid ({r.status_code})")
    o = q1("select confirmed_at, confirmed_ip_hash, token_hash from prospect_email_optins where prospect_id = $1::uuid "
           "and confirmed_at is not null", pa)
    check(o and o["confirmed_ip_hash"] and o["token_hash"] is None, "confirmation time and hashed IP kept, link gone")
    check(qv("select email_optin_confirmed_at is not null from prospects where id = $1::uuid", pa), "consent counts now")
    login(c, owner)
    exp = c.get(f"/api/prospector/{pa}/export").json()
    check(any(x["confirmed_at"] and x["wording_version"] == "v2" for x in exp.get("email_optins", []))
          and "token_hash" not in json.dumps(exp), "the Art. 15 export lists the consent and its confirmation")

    # Expired: the owner records a consent in the Prospector for Beta.
    login(c, owner)
    fake = FakeMail()
    use_mail(fake)
    try:
        r = c.patch(f"/api/prospector/{pb}", json={"consent_email": True})
    finally:
        no_mail()
    check(r.status_code == 200 and r.json().get("optin_mail") == mailer.SENT and fake.sent
          and fake.sent[0]["to"] == f"beta-{PID}@beta-local.example.com",
          f"a consent recorded by the owner gets its link too ({r.json().get('optin_mail')})")
    check(qv("select wording_version from prospect_email_optins where prospect_id = $1::uuid", pb) == "owner_record",
          "marked as recorded by the owner")
    tok_b = token_of(fake.sent[0])
    ex("update prospect_email_optins set expires_at = now() - interval '1 minute' where prospect_id = $1::uuid", pb)
    c.cookies.clear()
    check(c.get(f"{OPEN}/optin/{tok_b}").json()["state"] == "expired", "an old link reads as expired")
    r = c.post(f"{OPEN}/optin/{tok_b}", json={"confirm": True})
    check(r.status_code == 410 and r.json()["state"] == "expired", f"and does not confirm ({r.status_code})")
    check(qv("select email_optin_confirmed_at from prospects where id = $1::uuid", pb) is None, "Beta not confirmed")

    # Wrong address: the consent moved to another address after the link went.
    login(c, owner)
    fake = FakeMail()
    use_mail(fake)
    try:
        c.patch(f"/api/prospector/{pc}", json={"consent_email": True})
        tok_c1 = token_of(fake.sent[-1])
        c.patch(f"/api/prospector/{pc}", json={"consent_email": False})
        new_c = f"neu-{PID}@gamma-local.example.com"
        c.patch(f"/api/prospector/{pc}", json={"email": new_c, "consent_email": True})
        tok_c2 = token_of(fake.sent[-1])
    finally:
        no_mail()
    check(fake.sent[-1]["to"] == new_c and tok_c1 != tok_c2, "a consent for a new address gets its own link")
    c.cookies.clear()
    r = c.post(f"{OPEN}/optin/{tok_c1}", json={"confirm": True})
    check(r.status_code == 404, f"the link for the withdrawn consent confirms nothing ({r.status_code})")
    ex("update prospects set email_consent_address = $2 where id = $1::uuid", pc, f"x-{PID}@gamma-local.example.com")
    r = c.post(f"{OPEN}/optin/{tok_c2}", json={"confirm": True})
    check(r.status_code == 409 and r.json()["state"] == "wrong_address",
          f"a link for an address the consent is no longer for is refused ({r.status_code})")
    check(qv("select email_optin_confirmed_at from prospects where id = $1::uuid", pc) is None, "Gamma not confirmed")
    ex("update prospects set email_optin_confirmed_at = now() where id = $1::uuid", pc)
    ex("update prospects set email_consent_address = $2 where id = $1::uuid", pc, f"y-{PID}@gamma-local.example.com")
    check(qv("select email_optin_confirmed_at from prospects where id = $1::uuid", pc) is None,
          "a confirmation never carries over to another address, whatever changes it (trigger)")

    print("\n── the hourly tick: one send per step ──")
    check(qv("select count(*) from pg_indexes where indexname = 'campaign_events_email_once'") == 1,
          "the unique send claim exists (migration 096)")
    fake = FakeMail()
    use_mail(fake)
    try:
        async def two():
            return await asyncio.gather(cr.tick(), cr.tick())
        res = c.portal.call(two)
        res2 = c.portal.call(cr.tick)
    finally:
        no_mail()
    to = [x["to"] for x in fake.sent]
    check(to == [form_mail], f"two runs at once and one after: one e-mail, to the confirmed address only ({to})")
    check(fake.sent and fake.sent[0].get("sender") == CAMPAIGN_FROM, "from the campaign sender")
    check(res2["sent"] == 0, "the next hour sends nothing more")

    print("\n── objection with a grace period ──")
    os.environ["OBJECTION_GRACE_DAYS"] = "14"
    ex("insert into prospect_build_queue (campaign_id, prospect_id) values ($1::uuid, $2::uuid)", cid, pb)
    c.cookies.clear()
    info = c.get(f"{OPEN}/{rb['code']}").json()
    check(info.get("objection_grace_days") == 14 and info.get("consent_wording_version") == "v2",
          "the page knows the grace period and the consent wording")
    r = c.post(f"{OPEN}/{rb['code']}/objection", json={"confirm": True})
    b = r.json()
    check(r.status_code == 200 and b.get("erased") is False and b.get("erase_on"), f"blocked, erasure dated ({b})")
    p = q1("select do_not_contact, objection_erase_after from prospects where id = $1::uuid", pb)
    check(p and p["do_not_contact"] and p["objection_erase_after"] is not None, "blocked at once, data kept for now")
    check(qv("select status from prospect_build_queue where prospect_id = $1::uuid", pb) == "cancelled",
          "its queued preview build is cancelled")
    check(qv("select count(*) from campaign_events where campaign_id = $1::uuid and outcome = 'objection_blocked'",
             cid) == 1, "the campaign log says so")
    res = c.portal.call(orr.erase_due_objections)
    check(res["objections_erased"] == 0 and qv("select count(*) from prospects where id = $1::uuid", pb) == 1,
          "not erased before the date")
    ex("update prospects set objection_erase_after = now() - interval '1 minute' where id = $1::uuid", pb)
    res = c.portal.call(orr.erase_due_objections)
    check(res["objections_erased"] == 1 and qv("select count(*) from prospects where id = $1::uuid", pb) == 0,
          f"erased once the period is over ({res})")
    check(qv("select objections_erased from campaigns where id = $1::uuid", cid) == 1, "the campaign keeps a count")

    print("\n── objection from a customer: flagged, not erased ──")
    pd = prospect(f"Malerei Delta {PID}", "+43 1 555 1104", f"delta-{PID}@delta-local.example.com")
    login(c, owner)
    cid_d, dd = campaign("Kunde", [pd], email_step=False)
    rd = rec_of(dd, pd)
    ex("update prospects set status = 'customer' where id = $1::uuid", pd)
    c.cookies.clear()
    r = c.post(f"{OPEN}/{rd['code']}/objection", json={"confirm": True})
    check(r.status_code == 200 and r.json().get("kept") is True, f"accepted, kept for the owner ({r.text[:120]})")
    p = q1("select do_not_contact, objection_review_at, objection_review_note, objection_erase_after "
           "from prospects where id = $1::uuid", pd)
    check(p and p["do_not_contact"] and p["objection_review_at"] and "Kunde" in (p["objection_review_note"] or "")
          and p["objection_erase_after"] is None, f"blocked and flagged with a note ({p and p['objection_review_note']})")
    check(c.portal.call(orr.erase_due_objections)["objections_erased"] == 0
          and qv("select count(*) from prospects where id = $1::uuid", pd) == 1, "the job does not erase it")
    check(qv("select count(*) from notifications where kind = 'campaign_objection' and link_to like $1",
             f"%{pd}%") >= 1, "the owner is notified")
    login(c, owner)
    rr = rec_of(c.get(f"{API}/{cid_d}").json(), pd)
    check("Kunde" in (rr.get("objection_review_note") or ""), "the campaign file shows the note")
    pp = c.get(f"/api/prospector/{pd}").json()["prospect"]
    check("Kunde" in (pp.get("objection_review_note") or ""), "so does the Prospector")
    r = c.post(f"{OUT}/prospects/{pd}/objection-review")
    check(r.status_code == 200 and qv("select objection_review_at is null and do_not_contact from prospects "
                                      "where id = $1::uuid", pd), "the owner clears the flag, the block stays")
    check(c.post(f"{OUT}/prospects/{pd}/objection-review").status_code == 409, "nothing left to review")

    print("\n── objection without a grace period: erased at once ──")
    os.environ.pop("OBJECTION_GRACE_DAYS", None)
    pe = prospect(f"Malerei Epsilon {PID}", "+43 1 555 1105")
    _, de = campaign("Sofort", [pe], email_step=False)
    c.cookies.clear()
    r = c.post(f"{OPEN}/{rec_of(de, pe)['code']}/objection", json={"confirm": True})
    check(r.status_code == 200 and r.json().get("erased") is True
          and qv("select count(*) from prospects where id = $1::uuid", pe) == 0, "erased at once, as before")

    print("\n── retention: off, dry run, real run ──")
    login(c, owner)
    r = c.get(f"{OUT}/retention")
    check(r.status_code == 200 and r.json() == {"enabled": False, "days": None, "due": None}, f"off when unset ({r.json()})")
    check(c.portal.call(orr.purge_retention) == {"prospect_retention": "off"}, "and the job deletes nothing")
    os.environ["PROSPECT_RETENTION_DAYS"] = "365"
    old = "now() - interval '400 days'"
    stale = qv(f"insert into prospects (source, name, category_key, city, country, created_at, last_activity_at) "
               f"values ('manual', $1, 'painting', 'Wien', 'AT', {old}, {old}) returning id::text", f"Alt {PID}")
    consented = qv(f"insert into prospects (source, name, category_key, city, country, created_at, last_activity_at, "
                   f"consent_phone_at) values ('manual', $1, 'painting', 'Wien', 'AT', {old}, {old}, now()) "
                   f"returning id::text", f"Alt Einwilligung {PID}")
    in_campaign = prospect(f"Alt Kampagne {PID}", "+43 1 555 1106")
    _, _x = campaign("Laufend", [in_campaign], email_step=False)
    ex(f"update prospects set created_at = {old}, last_activity_at = {old} where id = $1::uuid", in_campaign)
    recent = qv("insert into prospects (source, name, category_key, city, country) "
                "values ('manual', $1, 'painting', 'Wien', 'AT') returning id::text", f"Neu {PID}")
    r = c.get(f"{OUT}/retention").json()
    check(r["enabled"] is True and r["days"] == 365 and r["due"] == 1, f"the dry run counts only the one due ({r})")
    check(qv("select count(*) from prospects where id = $1::uuid", stale) == 1, "and deletes nothing")
    res = c.portal.call(orr.purge_retention)
    gone = {k: qv("select count(*) from prospects where id = $1::uuid", v)
            for k, v in {"stale": stale, "consented": consented, "in_campaign": in_campaign, "recent": recent}.items()}
    check(res["prospects_retention_deleted"] == 1 and gone == {"stale": 0, "consented": 1, "in_campaign": 1, "recent": 1},
          f"the real run deletes exactly that one ({res}, {gone})")
    check(qv("select count(*) from prospect_erasures where reason like 'Aufbewahrungsfrist%'") == 1,
          "an erasure record without a name")
    check(c.get(f"{OUT}/retention").json()["due"] == 0, "nothing due afterwards")
    os.environ.pop("PROSPECT_RETENTION_DAYS", None)

    print("\n── bulk preview builds: cap, queue, cancel ──")
    # API builds (they have a cost); the chat mode is counts only (test_outreach.py).
    real_chat = site_builder_chat.configured
    site_builder_chat.configured = lambda: False
    nodemo = [prospect(f"Ohne Vorschau {i} {PID}", f"+43 1 555 12{i:02d}", demo=False) for i in range(3)]
    other = prospect(f"Andere Kampagne {PID}", "+43 1 555 1299", demo=False)
    cid_q, _ = campaign("Vorschau", nodemo + [pa], email_step=False)
    cid_o, _ = campaign("Andere", [other], email_step=False)
    ex("insert into platform_settings (key, value) values ('site_builder_limits', $1) "
       "on conflict (key) do update set value = excluded.value",
       json.dumps({"monthly_usd": 20, "max_concurrent": 5}))
    r = c.get(f"{OUT}/campaigns/{cid_q}/builds")
    b = r.json()
    check(r.status_code == 200 and b["candidates"] == 3, f"three recipients without a preview ({b.get('candidates')})")
    cost = b["cost"]
    check(cost["max_usd"] == 3 * site_builder.budget_usd() and cost["expected_usd"] is None
          and cost["left_usd"] == 20 and cost["fit"] == 2,
          f"cost only from the build budget, no invented price; two fit in the month ({cost})")
    r = c.post(f"{OUT}/campaigns/{cid_q}/builds", json={"expected": 2})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "changed", "a stale count is asked again")
    r = c.post(f"{OUT}/campaigns/{cid_q}/builds", json={"expected": 3})
    check(r.status_code == 200 and r.json()["added"] == 3 and r.json()["queue"]["queued"] == 3, f"queued ({r.text[:120]})")
    r = c.post(f"{OUT}/campaigns/{cid_o}/builds", json={"expected": 1})
    check(r.status_code == 200 and r.json()["added"] == 1, "another campaign queues its own")
    check(c.post(f"{OUT}/campaigns/{cid_q}/builds", json={"expected": 0}).json()["added"] == 0,
          "queueing again adds nothing")

    started = []

    async def fake_start(pid, by):
        started.append(pid)
        return await site_builder.PgJobStore(pg).create(pid, by, site_builder.budget_usd())

    async def no_poll(*_a, **_k):
        return None

    real = (orr.start_one, orr._advance_running, site_builder.missing_config)
    orr.start_one, orr._advance_running = fake_start, no_poll
    site_builder.missing_config = lambda: []
    try:
        res = c.portal.call(orr.process_build_queue, 120.0)
    finally:
        orr.start_one, orr._advance_running, site_builder.missing_config = real
    check(res["builds_started"] == 2 and len(started) == 2 and "Monatsbudget" in (res.get("waiting_reason") or ""),
          f"two start, the rest waits for the monthly budget ({res})")
    b = c.get(f"{OUT}/campaigns/{cid_q}/builds").json()
    check(b["queue"]["started"] + b["queue"]["queued"] == 3 and b["queue"]["queued"] >= 1
          and b["waiting_reason"], f"the file shows what runs and what waits ({b['queue']})")
    r = c.delete(f"{OUT}/campaigns/{cid_o}/builds")
    check(r.status_code == 200 and qv("select count(*) from prospect_build_queue where campaign_id = $1::uuid "
                                      "and status = 'queued'", cid_q) == b["queue"]["queued"],
          "cancelling another campaign's queue leaves this one alone")
    r = c.delete(f"{OUT}/campaigns/{cid_q}/builds")
    check(r.status_code == 200 and r.json()["cancelled"] == b["queue"]["queued"]
          and r.json()["queue"]["queued"] == 0 and r.json()["queue"]["started"] == 2,
          f"cancel: what waited is cancelled, what runs runs on ({r.json().get('queue')})")
    check(c.get(f"{OUT}/campaigns/00000000-0000-0000-0000-000000000000/builds").status_code == 404, "unknown campaign: 404")
    site_builder_chat.configured = real_chat

    print("\n── a business account: 403 on every owner route ──")
    login(c, betrieb)
    routes = [("get", f"{OUT}/status"), ("get", f"{OUT}/retention"),
              ("post", f"{OUT}/prospects/{pa}/optin-mail"), ("post", f"{OUT}/prospects/{pd}/objection-review"),
              ("get", f"{OUT}/campaigns/{cid_q}/builds"), ("post", f"{OUT}/campaigns/{cid_q}/builds"),
              ("delete", f"{OUT}/campaigns/{cid_q}/builds")]
    bad = []
    before = qv("select count(*) from prospect_build_queue")
    for method, path in routes:
        kw = {"json": {"expected": 0}} if method == "post" else {}
        st_ = getattr(c, method)(path, **kw).status_code
        if st_ != 403:
            bad.append(f"{method.upper()} {path} → {st_}")
    check(not bad, f"all {len(routes)} owner routes answer 403 ({bad})")
    check(qv("select count(*) from prospect_build_queue") == before, "and nothing changed")
    c.cookies.clear()
    check(c.get(f"{OUT}/status").status_code == 401, "signed out: 401")

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED")
sys.exit(1 if fails else 0)
