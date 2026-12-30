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

from fastapi.testclient import TestClient  # noqa: E402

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
    """Stands in for the mail provider: records what would have been sent."""

    def __init__(self, ok=True, delay=0.0):
        self.ok, self.delay, self.sent = ok, delay, []

    async def send(self, **kw):
        if self.delay:
            await asyncio.sleep(self.delay)
        self.sent.append(kw)
        return self.ok


REAL_SEND, REAL_CONFIGURED = mailer.send, mailer.configured


def use_mail(fake):
    mailer.send = fake.send
    mailer.configured = lambda: True


def no_mail():
    mailer.send, mailer.configured = REAL_SEND, REAL_CONFIGURED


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
    p = q1("select email::text as email, email_consent_address::text as ca, consent_email_at, consent_phone_at, emails "
           "from prospects where id = $1::uuid", pa)
    check(p["email"] == f"alpha-{PID}@alpha-local.example.com", "the stored address stays the business's address")
    check(p["ca"] == form_mail and p["consent_email_at"] and p["consent_phone_at"],
          f"the consent is stored with the address it was given for ({p['ca']})")
    check(form_mail in (p["emails"] or []), "and the new address is known for blocking and erasure")
    ev = qv("select body from prospect_activities where prospect_id = $1::uuid and kind = 'consent'", pa)
    check(ev and form_mail in ev, "the consent evidence names the address")
    for i in range(2):
        r = c.post(f"{OPEN}/{ra['code']}/callback", json={"name": "Anna Alpha", "phone": "0664 1234567"})
    check(r.status_code == 200, f"third request of the day still ok ({r.status_code})")
    r = c.post(f"{OPEN}/{ra['code']}/callback", json={"name": "Anna Alpha", "phone": "0664 1234567"})
    check(r.status_code == 429, f"the fourth is rate limited ({r.status_code})")
    # Cross-check: one code never touches another business.
    check(qv("select callback_at is null from campaign_recipients where id = $1::uuid", rc["id"]),
          "the other businesses are untouched")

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
        check(pv["to"] == form_mail and pv["reply_to"] == SENDER_MAIL and pv["from"] == mailer._sender(),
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
    # (Set directly: the Prospector's own address edit casts to citext by name,
    # which the scratch database keeps outside the search path.)
    c.portal.call(pg.execute, "update prospects set email = $2 where id = $1::uuid", pc,
                  f"gamma-{PID}@gamma-local.example.com")
    r = c.patch(f"/api/prospector/{pc}", json={"consent_email": True})
    check(r.status_code == 200, f"consent ticked in the Prospector ({r.status_code} {r.text[:120]})")
    check(qv("select email_consent_address::text from prospects where id = $1::uuid", pc)
          == f"gamma-{PID}@gamma-local.example.com", "stored with the address it was given for")
    c.patch(f"/api/prospector/{pc}", json={"consent_email": False})
    check(qv("select email_consent_address from prospects where id = $1::uuid", pc) is None,
          "withdrawn: the address goes with it")

    print("\n── invite from the campaign file ──")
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
