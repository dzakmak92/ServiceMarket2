"""Kampagnen through the real routes and a real database (migrations 094, 096).

The owner creates a campaign for three businesses, starts it, prints the
letters, marks them sent; the businesses open their preview page, ask for a
call back, one objects. Pinned here as well: the safety rules of migration
096 (campaign e-mail off by default, consent per address, one send per
business and step even with two ticks at once, German calls only with
consent unless the owner switches presumed consent on), the Reply-To of the
call-back mail, the invite from the campaign file, the sandbox of the demo,
and that a business account gets 403 on every owner route. Needs a scratch
database with all migrations:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_campaign_routes_db.py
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

os.environ.setdefault("JWT_SECRET", "kampagne-local-only-not-a-secret")
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ.pop("RESEND_API_KEY", None)
os.environ.pop("SMTP_HOST", None)
os.environ.pop("MAIL_FROM", None)
os.environ["FRONTEND_URL"] = "https://app.kampagne.test"
# Campaign mail goes out only from its own sender (migration 105); unset,
# the switch cannot be turned on (tests/test_outreach_db.py).
os.environ["CAMPAIGN_MAIL_FROM"] = "Kampagne <versand@kampagne-local.example.com>"
os.environ.pop("OBJECTION_GRACE_DAYS", None)
os.environ.pop("PROSPECT_RETENTION_DAYS", None)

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

from db import pg  # noqa: E402
from routes import campaign_routes as cr  # noqa: E402
from services import mailer  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


PID = os.getpid()
PW = "Sichergenug!23"
API = "/api/campaigns"
OPEN = "/api/campaign-open"
SENDER_MAIL = "kampagne@absender-local.example.com"


def signup(c, tag):
    email = f"kp-{tag}-{PID}@kampagne-local.example.com"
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


def q(sql, *a):
    return c.portal.call(pg.fetch, sql, *a)


def q1(sql, *a):
    return c.portal.call(pg.fetchrow, sql, *a)


def qv(sql, *a):
    return c.portal.call(pg.fetchval, sql, *a)


def prospect(name, country, phone, email, city="Wien", postal="1100"):
    pid = qv("insert into prospects (source, name, category_key, street, postal_code, city, country, phone, email) "
             "values ('manual', $1, 'painting', 'Hauptstraße 1', $2, $3, $4, $5, $6) returning id::text",
             name, postal, city, country, phone, email)
    c.portal.call(pg.execute,
                  "insert into prospect_demos (prospect_id, kind, title, html) values ($1::uuid, 'site', 'Demo', $2)",
                  pid, "<!DOCTYPE html><html><body><h1>Demo</h1><script>document.title='x'</script></body></html>")
    return pid


def rec_of(d, pid):
    return next(r for r in d["recipients"] if r["prospect_id"] == pid)


class FakeMail:
    """Stands in for the mail provider: records what would have been sent.
    `status` is what send_status() answers (sent, refused, unclear)."""

    def __init__(self, ok=True, delay=0.0, status=None):
        self.ok, self.delay, self.sent = ok, delay, []
        self.status = status or (mailer.SENT if ok else mailer.REFUSED)

    async def send(self, **kw):
        return await self.send_status(**kw) == mailer.SENT

    async def send_status(self, **kw):
        if self.delay:
            await asyncio.sleep(self.delay)
        self.sent.append(kw)
        return self.status


REAL = (mailer.send, mailer.send_status, mailer.configured, mailer.idempotent)


def use_mail(fake, idempotent=False):
    mailer.send, mailer.send_status = fake.send, fake.send_status
    mailer.configured = lambda: True
    mailer.idempotent = lambda: idempotent


def no_mail():
    mailer.send, mailer.send_status, mailer.configured, mailer.idempotent = REAL


def confirm_optin(c, pid, mail=None):
    """The business clicks the confirmation link sent to its consented
    address (double opt-in, migration 105): the owner sends it from the
    Prospector (or the hourly tick did, `mail`), the link in the mail is
    redeemed on the public page."""
    import re
    if mail is not None:
        class fake:  # noqa: N801 — the mail the tick sent
            sent = [mail]
    else:
        fake = FakeMail()
        use_mail(fake)
        try:
            r = c.post(f"/api/outreach/prospects/{pid}/optin-mail")
        finally:
            no_mail()
        assert r.status_code == 200 and fake.sent, (r.status_code, r.text[:200])
    token = re.search(r"/einwilligung/([A-Za-z0-9_-]+)", fake.sent[-1]["text"]).group(1)
    r = c.post(f"/api/campaign-open/optin/{token}", json={"confirm": True})
    assert r.status_code == 200 and r.json()["state"] == "confirmed", (r.status_code, r.text[:200])
    return fake.sent[-1]


with TestClient(entry.app) as c:
    print("\n── accounts ──")
    betrieb = signup(c, "betrieb")
    owner = signup(c, "owner")
    c.portal.call(pg.execute, "update users set role = 'admin' where email = $1", owner)
    login(c, owner)

    pa = prospect(f"Malerei Alpha {PID}", "AT", "+43 1 555 0101", f"alpha-{PID}@alpha-local.example.com")
    pb = prospect(f"Maler Beta {PID}", "DE", "+49 30 555 0202", f"beta-{PID}@beta-local.example.com",
                  city="Berlin", postal="10115")
    pc = prospect(f"Malerei Gamma {PID}", "AT", "+43 1 555 0303", None)

    print("\n── settings: safe defaults ──")
    r = c.get(f"{API}/settings")
    check(r.status_code == 200, f"owner reads the settings ({r.status_code})")
    s = r.json()
    check(s["email_enabled"] is False, "campaign e-mail is off by default")
    check(s["de_presumed_phone"] is False, "presumed consent for German calls is off by default")
    r = c.put(f"{API}/settings", json={"sender_name": "Max Muster", "sender_company": "Muster Web",
                                       "sender_address": "Musterweg 1\n1010 Wien", "sender_email": SENDER_MAIL,
                                       "sender_phone": "+43 1 000"})
    check(r.status_code == 200 and r.json()["sender_email"] == SENDER_MAIL, f"sender saved ({r.status_code})")
    check(r.json()["email_enabled"] is False, "saving the sender leaves the e-mail switch as it was")
    r = c.put(f"{API}/settings", json={"sender_email": "nicht richtig\nBcc: x@y.at"})
    check(r.status_code == 422, f"a broken sender address is refused ({r.status_code})")

    print("\n── create, German call rule, start ──")
    r = c.post(API, json={"name": f"Test {PID}", "country": "AT", "prospect_ids": [pa, pb, pc]})
    check(r.status_code == 201, f"campaign created ({r.status_code} {r.text[:120]})")
    d = r.json()
    cid = d["campaign"]["id"]
    check(d["added"]["added"] == 3, f"three businesses added ({d['added']})")
    ra, rb, rc = rec_of(d, pa), rec_of(d, pb), rec_of(d, pc)
    check(rb["rules"]["phone"] == {**rb["rules"]["phone"], "allowed": False, "code": "de_phone_consent"},
          f"German business without consent: no call ({rb['rules']['phone']['code']})")
    call_n = next(s["n"] for s in d["steps"] if s["channel"] == "call")
    letter = next(s for s in d["steps"] if s["channel"] == "letter")
    check(d["next"]["count"] == 3 and sum(letter["counts"].values()) == 3,
          f"a draft counts each business once ({d['next']['count']}, {letter['counts']})")
    check(rb["steps"][str(call_n)]["reason"] == "de_phone_consent", "the call step is skipped for it")
    check(d["de_presumed_phone"] is False and d["email_enabled"] is False, "the file shows both switches off")

    r = c.post(f"{API}/{cid}/start", json={})
    check(r.status_code == 200 and r.json()["campaign"]["status"] == "running", f"started ({r.status_code} {r.text[:160]})")

    r = c.post(f"{API}/{cid}/recipients/{rb['id']}/events", json={"kind": "call", "outcome": "reached"})
    check(r.status_code == 409, f"logging a call to the German business is refused ({r.status_code})")

    r = c.put(f"{API}/settings", json={"de_presumed_phone": True})
    check(r.json()["de_presumed_phone"] is True, "owner switches presumed consent on")
    n_set = qv("select count(*) from campaign_events where campaign_id = $1::uuid "
               "and outcome = 'setting_de_presumed_phone'", cid)
    check(n_set == 1, f"the switch is in the campaign log ({n_set})")
    rb2 = rec_of(c.get(f"{API}/{cid}").json(), pb)
    check(rb2["rules"]["phone"]["allowed"] and rb2["rules"]["phone"].get("presumed"),
          "with the switch on, the German business may be called with care")
    r = c.post(f"{API}/{cid}/recipients/{rb['id']}/events", json={"kind": "call", "outcome": "reached"})
    check(r.status_code == 422, f"a presumed-consent call without a reason is refused ({r.status_code})")
    r = c.post(f"{API}/{cid}/recipients/{rb['id']}/events",
               json={"kind": "call", "outcome": "reached", "body": "hat auf Messe nach Website gefragt"})
    check(r.status_code == 200, f"with its reason the call is logged ({r.status_code} {r.text[:120]})")
    ev = q1("select body from campaign_events where recipient_id = $1::uuid and kind = 'call'", rb["id"])
    check(ev and "Mutmaßliche Einwilligung" in ev["body"] and "Messe" in ev["body"],
          f"the log names the basis and the reason ({ev and ev['body']})")
    act = qv("select count(*) from prospect_activities where prospect_id = $1::uuid and body like '%Mutmaßliche%'", pb)
    check(act >= 1, "the reason is in the business's own log too")
    aid = qv("select id::text from prospect_activities where prospect_id = $1::uuid and kind = 'call' "
             "and body like '%Mutmaßliche%'", pb)
    r = c.delete(f"/api/prospector/{pb}/activities/{aid}")
    check(r.status_code == 409, f"the logged reason cannot be deleted in the Prospector ({r.status_code})")
    try:
        c.portal.call(pg.execute, "delete from prospect_activities where id = $1::uuid", aid)
        gone = True
    except Exception:  # noqa: BLE001
        gone = False
    check(not gone and qv("select count(*) from prospect_activities where id = $1::uuid", aid) == 1,
          "nor in the database (migration 096)")
    n_audit = qv("select count(*) from audit_log where entity = 'campaign_settings' "
                 "and action = 'setting_de_presumed_phone'")
    check(n_audit >= 1, f"the switch is in the audit log, open campaign or not ({n_audit})")
    r = c.put(f"{API}/settings", json={"de_presumed_phone": False})
    check(r.json()["de_presumed_phone"] is False, "switched off again")
    r = c.post(f"{API}/{cid}/recipients/{rb['id']}/events",
               json={"kind": "call", "outcome": "reached", "body": "noch einmal"})
    check(r.status_code == 409, f"off again: the call is refused again ({r.status_code})")
    # The Prospector's own log follows the same rule.
    r = c.post(f"/api/prospector/{pb}/activities", json={"kind": "call", "outcome": "reached",
                                                         "body": "x", "art14_notice": True})
    check(r.status_code == 409, f"Prospector: German call without consent refused ({r.status_code})")

    print("\n── print, mark printed ──")
    r = c.get(f"{API}/{cid}/print", params={"step": 1})
    check(r.status_code == 200, f"print page ({r.status_code})")
    page = r.text
    n_sheets = page.count('<section class="sheet">')
    check(n_sheets == 3, f"one letter per business ({n_sheets})")
    check("<svg" in page, "the letters carry the QR code")
    check(f"/v/{ra['code']}/stop" in page and "DSGVO" in page, "and the privacy note with the objection link")
    check(f"https://app.kampagne.test/v/{ra['code']}" in page, "the QR text is the preview link")
    r = c.post(f"{API}/{cid}/steps/1/printed", json={"recipient_ids": [ra["id"], rb["id"], rc["id"]]})
    check(r.status_code == 200 and r.json()["printed"]["marked"] == 3, f"three marked sent ({r.text[:120]})")
    r = c.post(f"{API}/{cid}/steps/1/printed", json={"recipient_ids": [ra["id"]]})
    check(r.json()["printed"]["marked"] == 0, "marking again marks nothing")
    n = qv("select count(*) from campaign_events where campaign_id = $1::uuid and kind = 'letter_printed'", cid)
    check(n == 3, f"three letter events ({n})")
    check(qv("select art14_notified_at is not null from prospects where id = $1::uuid", pa), "Art. 14 notice recorded")
    r = c.get(f"{API}/{cid}/print", params={"step": 1})
    check('<section class="sheet">' in r.text and "nichts zu drucken" in r.text, "nothing left to print")

    print("\n── the public page: visits ──")
    c.cookies.clear()
    r = c.get(f"{OPEN}/{ra['code']}")
    check(r.status_code == 200 and r.json()["business"].startswith("Malerei Alpha"), f"business opens its page ({r.status_code})")
    check(r.headers.get("x-robots-tag", "").startswith("noindex"), "not indexed")
    c.get(f"{OPEN}/{ra['code']}")
    v = qv("select visits from campaign_recipients where id = $1::uuid", ra["id"])
    check(v == 1, f"a reload is not a second visit ({v})")
    r = c.get(f"{OPEN}/{rc['code']}", params={"peek": True})
    check(qv("select visits from campaign_recipients where id = $1::uuid", rc["id"]) == 0, "peek is not a visit")
    r = c.get(f"{OPEN}/nichtda2345")
    check(r.status_code == 404, f"an unknown code is 404 ({r.status_code})")
    r = c.get(f"{OPEN}/{ra['code']}/demo")
    csp = r.headers.get("content-security-policy", "")
    check(r.status_code == 200 and "sandbox" in csp and "allow-scripts" in csp and "allow-same-origin" not in csp,
          f"demo: scripts run in a sandbox without the app's origin ({csp})")
    login(c, owner)
    r = c.get(f"{OPEN}/{rc['code']}")
    check(r.json()["owner_view"] is True, "the owner is recognised")
    check(qv("select visits from campaign_recipients where id = $1::uuid", rc["id"]) == 0, "the owner's visit is not counted")

    print("\n── the public page: call-back form ──")
    c.cookies.clear()
    form_mail = f"chef-{PID}@alpha-neu-local.example.com"
    r = c.post(f"{OPEN}/{ra['code']}/callback", json={"name": "Bot", "phone": "0664 1234567", "website": "http://spam"})
    check(r.status_code == 200, f"honeypot answers ok ({r.status_code})")
    check(qv("select count(*) from campaign_events where recipient_id = $1::uuid and kind = 'callback'", ra["id"]) == 0,
          "but records nothing")
    r = c.post(f"{OPEN}/{ra['code']}/callback", json={"name": "Anna", "email": "a@b\nBcc: x@y.at"})
    check(r.status_code == 422, f"a broken address is refused ({r.status_code})")
    n_cb = qv("select count(*) from campaign_events where kind = 'callback'")
    r = c.post(f"{OPEN}/{ra['code']}/callback", json={"name": "Anna", "phone": "abc"})
    check(r.status_code == 422 and qv("select count(*) from campaign_events where kind = 'callback'") == n_cb,
          f"a phone number without digits is refused and not saved ({r.status_code})")
    fake = FakeMail()
    use_mail(fake)
    try:
        r = c.post(f"{OPEN}/{ra['code']}/callback",
                   json={"name": "Anna Alpha", "phone": "0664 1234567", "email": form_mail, "when": "vormittags",
                         "consent_email": True, "consent_phone": True})
    finally:
        no_mail()
    check(r.status_code == 200 and r.json()["consent"] == ["Telefon", "E-Mail"], f"call-back recorded ({r.text[:120]})")
    check(qv("select count(*) from campaign_events where recipient_id = $1::uuid and kind = 'callback'", ra["id"]) == 1,
          "a callback event")
    check(qv("select state from campaign_recipients where id = $1::uuid", ra["id"]) == "callback", "state: call-back open")
    nt = q1("select n.title, n.link_to from notifications n join users u on u.id = n.user_id "
            "where u.email = $1 and n.kind = 'campaign_callback'", owner)
    check(nt is not None and cid in nt["link_to"], "the owner gets a notification linking to the file")
    check(any(m["to"] == owner for m in fake.sent) and all(m.get("reply_to") == form_mail for m in fake.sent),
          f"the owner is mailed, Reply-To the business's address ({[(m['to'], m.get('reply_to')) for m in fake.sent]})")
    body = " ".join(m["text"] for m in fake.sent)
    check("Malerei Alpha" in body and "0664" not in body and "vormittags" not in body and form_mail not in body,
          "the mail names the business and links to the file; what it typed stays in the database")
    p = q1("select email::text as email, email_consent_address::text as ca, consent_email_at, consent_phone_at, emails "
           "from prospects where id = $1::uuid", pa)
    check(p["email"] == f"alpha-{PID}@alpha-local.example.com", "the stored address stays the business's address")
    check(p["ca"] == form_mail and p["consent_email_at"] and p["consent_phone_at"],
          f"the consent is stored with the address it was given for ({p['ca']})")
    check(form_mail in (p["emails"] or []), "and the new address is known for blocking and erasure")
    ev = qv("select body from prospect_activities where prospect_id = $1::uuid and kind = 'consent'", pa)
    check(ev and form_mail in ev, "the consent evidence names the address")
    fake = FakeMail()
    use_mail(fake)
    try:
        for i in range(2):
            r = c.post(f"{OPEN}/{ra['code']}/callback", json={"name": "Anna Alpha", "phone": "0664 1234567"})
    finally:
        no_mail()
    check(r.status_code == 200, f"third request of the day still ok ({r.status_code})")
    check(not fake.sent, f"one admin mail per business and hour ({len(fake.sent)} more)")
    r = c.post(f"{OPEN}/{ra['code']}/callback", json={"name": "Anna Alpha", "phone": "0664 1234567"})
    check(r.status_code == 429, f"the fourth is rate limited ({r.status_code})")
    # Cross-check: one code never touches another business.
    check(qv("select callback_at is null from campaign_recipients where id = $1::uuid", rc["id"]),
          "the other businesses are untouched")

    async def burst(code, n):
        import httpx
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=entry.app), base_url="http://burst.test") as ac:
            return await asyncio.gather(*[ac.post(f"{OPEN}/{code}/callback",
                                                  json={"name": f"Gamma {i}", "phone": "0664 7654321"})
                                          for i in range(n)])

    fake = FakeMail()
    use_mail(fake)
    try:
        res = c.portal.call(burst, rc["code"], 8)
    finally:
        no_mail()
    codes = sorted(x.status_code for x in res)
    n_cb = qv("select count(*) from campaign_events where recipient_id = $1::uuid and kind = 'callback'", rc["id"])
    check(codes.count(200) == 3 and codes.count(429) == 5 and n_cb == 3,
          f"8 requests at once against a limit of 3: exactly 3 accepted ({codes}, {n_cb} events)")
    n_admins = qv("select count(*) from users where deleted_at is null and role = 'admin'")
    check(len(fake.sent) <= n_admins, f"not one per request ({len(fake.sent)} mails, {n_admins} admins)")

    print("\n── e-mail: off by default, never from a GET, one send per step ──")
    login(c, owner)
    r = c.post(f"{API}/{cid}/pause")
    steps = [{"day_offset": s["day_offset"], "channel": s["channel"], "template_id": s["template_id"],
              "audience": s["audience"], "send_time": str(s["send_time"])[:5], "enabled": s["enabled"]}
             for s in r.json()["steps"]]
    tpl = qv("select id::text from campaign_templates where std_key = 'email_first'")
    steps.insert(1, {"day_offset": 0, "channel": "email", "template_id": tpl, "audience": "all",
                     "send_time": "00:00", "enabled": True})
    r = c.put(f"{API}/{cid}/steps", json={"steps": steps})
    check(r.status_code == 200, f"an e-mail step added ({r.status_code} {r.text[:160]})")
    email_n = next(s["n"] for s in r.json()["steps"] if s["channel"] == "email")
    c.post(f"{API}/{cid}/resume")
    d = c.get(f"{API}/{cid}").json()
    xa = rec_of(d, pa)["steps"].get(str(email_n)) or rec_of(d, pa)["steps"].get(email_n)
    check(xa["reason"] == "email_off", f"with e-mail off the step is skipped ({xa})")

    fake = FakeMail()
    use_mail(fake)
    try:
        res = c.portal.call(cr.tick)
        check(res["sent"] == 0 and res["email_enabled"] is False and not fake.sent, f"tick sends nothing while off ({res})")
        r = c.put(f"{API}/settings", json={"email_enabled": True})
        check(r.json()["email_enabled"] is True, "owner switches e-mail on")
        c.get(API)
        c.get(f"{API}/{cid}")
        check(not fake.sent and qv("select count(*) from campaign_events where kind = 'email_sent' "
                                    "and campaign_id = $1::uuid", cid) == 0,
              "reading the list and the file sends nothing")
        pv = c.get(f"{API}/{cid}/preview", params={"rid": ra["id"], "template_id": tpl}).json()
        check(pv["to"] is None and pv["consent_address"] == form_mail,
              f"an unconfirmed consent sends nothing yet ({pv['to']}, {pv['consent_address']})")
        res = c.portal.call(cr.tick)
        check(res["sent"] == 0 and res.get("optin_links_sent") == 1 and [m["to"] for m in fake.sent] == [form_mail],
              f"nor does the tick: it only sends the waiting consent its confirmation link ({res})")
        om = confirm_optin(c, pa, fake.sent[0] if fake.sent else None)
        fake.sent.clear()
        check(om["to"] == form_mail and om.get("sender") == mailer.campaign_sender()
              and om.get("reply_to") == SENDER_MAIL,
              f"the confirmation link went to the consented address, from the campaign sender ({om.get('sender')})")
        pv = c.get(f"{API}/{cid}/preview", params={"rid": ra["id"], "template_id": tpl}).json()
        check(pv["to"] == form_mail and pv["reply_to"] == SENDER_MAIL and pv["from"] == mailer.campaign_sender(),
              f"preview shows the real From, Reply-To and the consented To ({pv['from']}, {pv['reply_to']}, {pv['to']})")

        failing = FakeMail(ok=False)
        use_mail(failing)
        res = c.portal.call(cr.tick)
        check(res["sent"] == 0 and len(failing.sent) == 1, f"a failed send counts as not sent ({res})")
        check(qv("select count(*) from campaign_events where kind = 'email_sent' and campaign_id = $1::uuid", cid) == 0,
              "and gives its claim back")

        slow = FakeMail(delay=0.3)
        use_mail(slow)

        async def two_ticks():
            return await asyncio.gather(cr.tick(), cr.tick())

        out = c.portal.call(two_ticks)
        check(sum(o["sent"] for o in out) == 1 and len(slow.sent) == 1,
              f"two ticks at once: one e-mail ({out}, {len(slow.sent)} sent)")
        m = slow.sent[0] if slow.sent else {}
        check(m.get("to") == form_mail, f"it goes to the consented address, not the stored one ({m.get('to')})")
        check(m.get("reply_to") == SENDER_MAIL, "replies go to the sender from the settings")
        check(m.get("sender") == mailer.campaign_sender(), f"from the campaign sender ({m.get('sender')})")
        lu = (m.get("headers") or {}).get("List-Unsubscribe") or ""
        check(lu.startswith("<") and lu.endswith(">") and "/v/" in lu and lu.endswith("/stop>")
              and lu[1:-1] in m.get("text", ""),
              f"List-Unsubscribe names the objection link the footer carries ({lu})")
        rows = q("select outcome from campaign_events where kind = 'email_sent' and recipient_id = $1::uuid", ra["id"])
        check([x["outcome"] for x in rows] == ["sent"], f"one event, marked sent ({rows})")
        res = c.portal.call(cr.tick)
        check(res["sent"] == 0 and len(slow.sent) == 1, "a later tick sends nothing more")
        check(qv("select count(*) from campaign_events where kind = 'email_sent' and recipient_id = $1::uuid",
                 rb["id"]) == 0, "the business without consent got nothing")
        try:
            c.portal.call(pg.execute,
                          "insert into campaign_events (campaign_id, recipient_id, step_n, kind) "
                          "values ($1::uuid, $2::uuid, $3, 'email_sent')", cid, ra["id"], email_n)
            dup = True
        except Exception as exc:  # noqa: BLE001
            dup = "unique" not in str(exc).lower() and "campaign_events_email_once" not in str(exc)
        check(not dup, "the database refuses a second send of the same step")
    finally:
        no_mail()
        c.put(f"{API}/settings", json={"email_enabled": False})

    print("\n── consent address: a later address change does not move the consent ──")
    c.portal.call(pg.execute, "update prospects set email = $2 where id = $1::uuid", pa,
                  f"neu-{PID}@alpha-local.example.com")
    pv = c.get(f"{API}/{cid}/preview", params={"rid": ra["id"], "template_id": tpl}).json()
    check(pv["to"] == form_mail, f"campaign mail still goes to the consented address ({pv['to']})")
    # Consent recorded in the Prospector is for the address stored then.
    r = c.patch(f"/api/prospector/{pc}", json={"consent_email": True})
    check(r.status_code == 422, f"no address stored: no consent ({r.status_code})")
    r = c.patch(f"/api/prospector/{pc}", json={"email": f"gamma-{PID}@gamma-local.example.com"})
    check(r.status_code == 200, f"address stored in the Prospector ({r.status_code} {r.text[:120]})")
    r = c.patch(f"/api/prospector/{pc}", json={"consent_email": True})
    check(r.status_code == 200, f"consent ticked in the Prospector ({r.status_code} {r.text[:120]})")
    check(qv("select email_consent_address::text from prospects where id = $1::uuid", pc)
          == f"gamma-{PID}@gamma-local.example.com", "stored with the address it was given for")
    c.patch(f"/api/prospector/{pc}", json={"consent_email": False})
    check(qv("select email_consent_address from prospects where id = $1::uuid", pc) is None,
          "withdrawn: the address goes with it")
    # A new address and the consent in one request: the consent is for the
    # new address (a column reference in the same UPDATE would read the old).
    new_mail = f"gamma-neu-{PID}@gamma-local.example.com"
    r = c.patch(f"/api/prospector/{pc}", json={"email": new_mail, "consent_email": True})
    p = q1("select email::text as email, email_consent_address::text as ca from prospects where id = $1::uuid", pc)
    check(r.status_code == 200 and p["email"] == new_mail and p["ca"] == new_mail,
          f"address and consent together: consent for the new address ({p})")
    r = c.patch(f"/api/prospector/{pc}", json={"email": "", "consent_email": False})
    r = c.patch(f"/api/prospector/{pc}", json={"email": "", "consent_email": True})
    check(r.status_code == 422, f"clearing the address and consenting at once is refused ({r.status_code})")
    c.patch(f"/api/prospector/{pc}", json={"email": f"gamma-{PID}@gamma-local.example.com"})

    csv_text = c.get(f"{API}/{cid}/export.csv").text
    line = next((x for x in csv_text.splitlines() if x.startswith("Malerei Alpha")), "")
    check("E-Mail mit Einwilligung" in csv_text and line.endswith(f";ja;{form_mail}"),
          f"the export names the consented address next to the consent ({line[-80:]})")
    pcsv = c.get("/api/prospector/export.csv", params={"q": f"Malerei Alpha {PID}"}).text
    check("email_consent_address" in pcsv.splitlines()[0] and form_mail in pcsv,
          "so does the Prospector's export")

    print("\n── invite from the campaign file ──")
    rc_state = qv("select state from campaign_recipients where id = $1::uuid", rb["id"])
    r = c.post(f"{API}/{cid}/recipients/{rb['id']}/invite")
    check(r.status_code == 409 and "Einladung" in r.text,
          f"no invite for a business without interest ({rc_state}: {r.status_code} {r.text[:80]})")
    r = c.patch(f"{API}/{cid}/recipients/{ra['id']}", json={"state": "customer"})
    check(r.status_code == 200, f"outcome customer ({r.status_code})")
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite")
    check(r.status_code == 200 and "/auth?invite=" in r.json()["url"], f"invite link created ({r.status_code} {r.text[:100]})")
    ev = q1("select body from campaign_events where recipient_id = $1::uuid and kind = 'note' and outcome = 'invite'",
            ra["id"])
    check(ev is not None and "Einladung" in ev["body"], "the invite is in the campaign log")
    check(qv("select invite_hash is not null from prospects where id = $1::uuid", pa), "the Prospector holds the invite")

    print("\n── another campaign cannot reach this one's businesses ──")
    r = c.post(API, json={"name": f"Zweite {PID}", "country": "AT", "prospect_ids": []})
    cid2 = r.json()["campaign"]["id"]
    check(c.post(f"{API}/{cid2}/recipients/{ra['id']}/invite").status_code == 404, "invite through another campaign: 404")
    check(c.get(f"{API}/{cid2}/preview", params={"rid": ra["id"], "template_id": tpl}).status_code == 404,
          "preview through another campaign: 404")
    check(c.patch(f"{API}/{cid2}/recipients/{ra['id']}", json={"state": "no_interest"}).status_code == 404,
          "outcome through another campaign: 404")

    print("\n── the consented address belongs to the business's identity ──")
    from routes import prospector_routes as prr
    pe = prospect(f"Malerei Epsilon {PID}", "AT", "+43 1 555 0505", f"info-{PID}@epsilon-local.example.com")
    pf = prospect(f"Malerei Phi {PID}", "AT", "+43 1 555 0606", f"info-{PID}@phi-local.example.com")
    pg_ = prospect(f"Malerei Gimel {PID}", "AT", "+43 1 555 0707", None)
    r = c.post(API, json={"name": f"Dritte {PID}", "country": "AT", "prospect_ids": [pe, pf, pg_]})
    cid3 = r.json()["campaign"]["id"]
    tpl2 = qv("select id::text from campaign_templates where std_key = 'email_first'")
    c.put(f"{API}/{cid3}/steps", json={"steps": [
        {"day_offset": 0, "channel": "email", "template_id": tpl2, "audience": "all", "send_time": "00:00", "enabled": True},
        {"day_offset": 0, "channel": "email", "template_id": tpl2, "audience": "all", "send_time": "00:00", "enabled": True},
    ]})
    r = c.post(f"{API}/{cid3}/start", json={})
    check(r.status_code == 200, f"e-mail-only campaign started ({r.status_code} {r.text[:160]})")
    d3 = r.json()
    re_, rf, rg = rec_of(d3, pe), rec_of(d3, pf), rec_of(d3, pg_)
    chef = f"chef-{PID}@privat-local.example.com"
    c.cookies.clear()
    r = c.post(f"{OPEN}/{re_['code']}/callback", json={"name": "Eva", "email": chef, "consent_email": True})
    check(r.status_code == 200, f"Epsilon consents for its owner's private address ({r.status_code})")
    login(c, owner)
    # A website rescore replaces the addresses found (prospector _SCORE_SQL).
    c.portal.call(pg.execute, prr._SCORE_SQL, pe, "good", 50, "{}", None, [f"info-{PID}@epsilon-local.example.com"])
    p = q1("select emails, do_not_contact from prospects where id = $1::uuid", pe)
    check(chef in (p["emails"] or []), f"after a rescore the consented address is still known ({p['emails']})")
    c.portal.call(pg.execute, "insert into prospect_suppressions (kind, value, reason) values ('email', $1, 'Test')", chef)
    check(qv("select do_not_contact from prospects where id = $1::uuid", pe),
          "a block-list entry for the consented address blocks the business")
    check(not c.portal.call(cr._sendable, pf, f"info-{PID}@phi-local.example.com"),
          "an address without consent is never sendable")

    # Phi: consent in the Prospector for X, the address later edited to Y.
    x_mail, y_mail = f"info-{PID}@phi-local.example.com", f"neu-{PID}@phi-local.example.com"
    c.patch(f"/api/prospector/{pf}", json={"consent_email": True})
    c.patch(f"/api/prospector/{pf}", json={"email": y_mail})
    p = q1("select email::text as email, email_consent_address::text as ca, emails from prospects where id = $1::uuid", pf)
    check(p["email"] == y_mail and p["ca"] == x_mail and x_mail in (p["emails"] or []),
          f"the consent stays with X, and X stays known ({p})")
    # Gimel: consent for a new address in one request.
    g_mail = f"gimel-{PID}@gimel-local.example.com"
    c.patch(f"/api/prospector/{pg_}", json={"email": g_mail, "consent_email": True})

    print("\n── e-mail: one per business and day, unclear sends, the backlog ──")
    c.put(f"{API}/settings", json={"email_enabled": True})
    confirm_optin(c, pf)
    confirm_optin(c, pg_)
    c.put(f"{API}/settings", json={"email_enabled": False})
    r = c.get(f"{API}/email-backlog")
    b = r.json()
    check(r.status_code == 200 and b["mails"] >= 4 and b["businesses"] >= 2,
          f"before switching on, the owner sees what would go at once ({b})")
    c.put(f"{API}/settings", json={"email_enabled": True})
    unclear = FakeMail(status=mailer.UNCLEAR)
    use_mail(unclear)
    try:
        res = c.portal.call(cr.tick, cid3)
    finally:
        no_mail()
    to = sorted(m["to"] for m in unclear.sent)
    check(to == sorted([x_mail, g_mail]), f"one e-mail each, to the consented addresses only ({to})")
    rows = q("select recipient_id::text as rid, step_n, outcome, id::text as id from campaign_events "
             "where campaign_id = $1::uuid and kind = 'email_sent' order by step_n", cid3)
    check(len(rows) == 2 and all(x["outcome"] == "unclear" for x in rows) and res["unclear"] == 2,
          f"a send that may have gone out keeps its claim as unclear ({[(x['step_n'], x['outcome']) for x in rows]})")
    check(sorted(m.get("idempotency_key") or "" for m in unclear.sent) == sorted(x["id"] for x in rows),
          "each send carries its claim as idempotency key")
    check({x["rid"] for x in rows} == {rf["id"], rg["id"]} and {x["step_n"] for x in rows} == {1},
          "the first step went to both, the second waits for another day")
    d3 = c.get(f"{API}/{cid3}").json()
    st = rec_of(d3, pf)["steps"]
    check(any(v["state"] == "unclear" for v in st.values()), f"the file says so ({st})")
    ok = FakeMail()
    use_mail(ok)                      # SMTP-like: no idempotency, no blind retry
    try:
        res = c.portal.call(cr.tick, cid3)
    finally:
        no_mail()
    check(not ok.sent, f"without an idempotency key nothing is sent again, and no second step the same day ({res})")
    use_mail(ok, idempotent=True)     # Resend: a retry under the same key cannot deliver twice
    try:
        res = c.portal.call(cr.tick, cid3)
    finally:
        no_mail()
    keys = sorted(m.get("idempotency_key") for m in ok.sent)
    check(keys == sorted(x["id"] for x in rows) and res["sent"] == 2,
          f"with one, the unclear sends are retried under their own keys ({keys})")
    check(all((m.get("headers") or {}).get("List-Unsubscribe", "").endswith("/stop>") for m in ok.sent),
          "a retried campaign e-mail carries List-Unsubscribe too")
    rows2 = q("select outcome from campaign_events where campaign_id = $1::uuid and kind = 'email_sent'", cid3)
    check(sorted(x["outcome"] for x in rows2) == ["sent", "sent"], f"and marked sent, once each ({rows2})")

    # A run stopped half way: the claim stays 'sending'. Later it reads as
    # unclear; the owner releases it and the next run (the next day) sends.
    stale_n = 2
    c.portal.call(pg.execute, "update campaign_events set created_at = now() - interval '1 day' "
                              "where campaign_id = $1::uuid and kind = 'email_sent'", cid3)
    c.portal.call(pg.execute,
                  "insert into campaign_events (campaign_id, recipient_id, step_n, kind, channel, outcome, body, created_at) "
                  "values ($1::uuid, $2::uuid, $3, 'email_sent', 'email', 'sending', 'E-Mail wird gesendet: x', "
                  "now() - interval '1 day')", cid3, rf["id"], stale_n)
    ok = FakeMail()
    use_mail(ok)
    try:
        c.portal.call(cr.tick, cid3)
    finally:
        no_mail()
    st = qv("select outcome from campaign_events where campaign_id = $1::uuid and recipient_id = $2::uuid "
            "and step_n = $3 and kind = 'email_sent'", cid3, rf["id"], stale_n)
    check(st == "unclear" and [m["to"] for m in ok.sent] == [g_mail],
          f"a claim left 'sending' becomes unclear and is not sent blindly again; the next day's step goes "
          f"to the other business ({st}, {[m['to'] for m in ok.sent]})")
    r = c.post(f"{API}/{cid3}/recipients/{rf['id']}/email/{stale_n}", json={"action": "release"})
    check(r.status_code == 200, f"the owner releases it ({r.status_code} {r.text[:100]})")
    use_mail(ok)
    try:
        c.portal.call(cr.tick, cid3)
    finally:
        no_mail()
    check([m["to"] for m in ok.sent].count(x_mail) == 1, "and the next run sends it")
    r = c.post(f"{API}/{cid3}/recipients/{rf['id']}/email/{stale_n}", json={"action": "release"})
    check(r.status_code == 404, f"a sent e-mail cannot be released ({r.status_code})")
    r = c.post(f"{API}/{cid}/recipients/{rf['id']}/email/{stale_n}", json={"action": "confirm"})
    check(r.status_code == 404, f"nor reached through another campaign ({r.status_code})")
    c.put(f"{API}/settings", json={"email_enabled": False})

    print("\n── erasure hashes the consented address too ──")
    r = c.request("DELETE", f"/api/prospector/{pf}", json={"reason": "Test: Löschung auf Wunsch"})
    check(r.status_code == 200, f"Phi erased ({r.status_code} {r.text[:100]})")
    from services import prospect_guard as pguard
    check(qv("select count(*) from prospect_suppressions where kind = 'email' and value = $1",
             pguard.hashed("email", x_mail)) == 1, "the consented address is on the block list as a hash")
    again = qv("insert into prospects (source, name, category_key, city, country, email) "
               "values ('manual', $1, 'painting', 'Wien', 'AT', $2) returning id::text", f"Phi neu {PID}", x_mail)
    check(again is None, "re-adding a business with that address is refused")

    print("\n── objection: blocked, erased, never again ──")
    c.cookies.clear()
    r = c.post(f"{OPEN}/{rb['code']}/objection", json={"confirm": True})
    check(r.status_code == 200 and r.json()["ok"], f"objection accepted ({r.status_code})")
    check(qv("select count(*) from prospects where id = $1::uuid", pb) == 0, "the business is erased")
    check(qv("select count(*) from campaign_recipients where id = $1::uuid", rb["id"]) == 0, "and its campaign rows")
    check(qv("select objections_erased from campaigns where id = $1::uuid", cid) == 1, "the campaign keeps a count")
    check(c.get(f"{OPEN}/{rb['code']}").status_code == 404, "its link is gone")
    check(qv("select count(*) from prospects where id = $1::uuid", pa) == 1, "the other businesses stay")
    again = qv("insert into prospects (source, name, category_key, city, country, phone) "
               "values ('manual', $1, 'painting', 'Berlin', 'DE', '+49 30 555 0202') returning id::text",
               f"Maler Beta neu {PID}")
    check(again is None, "re-adding it (same phone) is refused by the block trigger")

    print("\n── a business account: 403 on every owner route ──")
    login(c, betrieb)
    rid = ra["id"]
    routes = [
        ("get", API), ("post", API), ("get", f"{API}/settings"), ("put", f"{API}/settings"),
        ("get", f"{API}/templates"), ("post", f"{API}/templates"), ("patch", f"{API}/templates/{tpl}"),
        ("post", f"{API}/templates/{tpl}/copy"), ("delete", f"{API}/templates/{tpl}"),
        ("get", f"{API}/variables"), ("post", f"{API}/tick"),
        ("get", f"{API}/{cid}"), ("patch", f"{API}/{cid}"), ("delete", f"{API}/{cid2}"),
        ("put", f"{API}/{cid}/steps"), ("post", f"{API}/{cid}/start"), ("post", f"{API}/{cid}/pause"),
        ("post", f"{API}/{cid}/resume"), ("post", f"{API}/{cid}/finish"),
        ("post", f"{API}/{cid}/recipients"), ("patch", f"{API}/{cid}/recipients/{rid}"),
        ("delete", f"{API}/{cid}/recipients/{rid}"), ("post", f"{API}/{cid}/recipients/{rid}/events"),
        ("post", f"{API}/{cid}/recipients/{rid}/invite"),
        ("get", f"{API}/{cid}/preview?rid={rid}&template_id={tpl}"), ("get", f"{API}/{cid}/print?step=1"),
        ("post", f"{API}/{cid}/steps/1/printed"), ("get", f"{API}/{cid}/events"), ("get", f"{API}/{cid}/export.csv"),
    ]
    bad = []
    for method, path in routes:
        kw = {"json": {}} if method in ("post", "put", "patch") else {}
        st = getattr(c, method)(path, **kw).status_code
        if st != 403:
            bad.append(f"{method.upper()} {path} → {st}")
    check(not bad, f"all {len(routes)} owner routes answer 403 ({bad})")
    check(qv("select status from campaigns where id = $1::uuid", cid) == "running", "and nothing changed")
    c.cookies.clear()
    check(c.get(API).status_code == 401, "signed out: 401")

print("\nALL PASS" if not fails else f"\n{len(fails)} FAILED")
sys.exit(1 if fails else 0)
