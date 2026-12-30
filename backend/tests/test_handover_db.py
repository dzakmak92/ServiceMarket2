"""From prospect to customer (go-live wave 2, package W2-HANDOVER, migration 102),
through the real routes and a real database.

1. Invite from the campaign file: admin only (a business account gets 403),
   on the prospect's timeline with the campaign, "Einladung senden" only to
   the address with consent and only with a mail service.
2. Sign-up with the invite: the prospect is linked and becomes a customer,
   its campaign row ends as customer, the demo it was shown is kept on the
   account, and the onboarding gets the pre-fill (business name, address,
   postcode, city, phone, website, trade) and nothing else: no tax or legal
   field. Only the business itself reads it (cross-tenant).
3. Onboarding confirms or edits each field; the result is recorded. The
   trade taken from the prospect is not switched on: it waits for the admin
   in the trade-approval flow, which a business account cannot use.
4. The purge keeps the demo of the linked prospect and deletes an unlinked
   prospect's old demo.
5. A returned letter stops every later letter and postcard to that business,
   in this campaign and the next one, and only for that business, until the
   address is corrected.
6. The admin view of a business shows where it came from.

Needs a scratch database with migrations through 102:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_handover_db.py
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

os.environ.setdefault("JWT_SECRET", "handover-local-only-not-a-secret")
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ.pop("RESEND_API_KEY", None)
os.environ.pop("SMTP_HOST", None)
os.environ.pop("MAIL_FROM", None)
os.environ.pop("REGISTRATION_MODE", None)
os.environ["REGISTER_MAX_PER_IP"] = "0"
os.environ["FRONTEND_URL"] = "https://app.handover.test"

from fastapi.testclient import TestClient  # noqa: E402


async def _search_path():
    """A database made from a template loses the template's search path; the
    Prospector's citext casts need the extensions schema on it."""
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
from services import cron_jobs, mailer  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


PID = os.getpid()
PW = "Sichergenug!23"
API = "/api/campaigns"
DOM = "handover-local.example.com"


def mail(tag):
    return f"ho-{tag}-{PID}@{DOM}"


def register(c, email, invite=None):
    c.cookies.clear()
    body = {"email": email, "password": PW, "name": f"Inhaber {email.split('@')[0]}",
            "accepted_terms": True, "accepted_privacy": True}
    if invite:
        body["invite"] = invite
    return c.post("/api/auth/register", json=body)


def login(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code < 400, r.text[:200]


def onboarding_body(**kw):
    body = {"country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
            "contact_person": "Inhaber Test", "company_name": "Betrieb Test", "lang": "de",
            "trades": ["painting"], "is_kleinunternehmer": False}
    body.update(kw)
    return body


def q1(sql, *a):
    return c.portal.call(pg.fetchrow, sql, *a)


def qv(sql, *a):
    return c.portal.call(pg.fetchval, sql, *a)


def ex(sql, *a):
    return c.portal.call(pg.execute, sql, *a)


def prospect(name, *, category="maler", street="Hauptstraße 1", postal="1100", city="Wien",
             phone=None, email=None, website=None, demo=True):
    pid = qv("insert into prospects (source, name, category_key, street, postal_code, city, country, "
             "phone, email, website) values ('manual', $1, $2, $3, $4, $5, 'AT', $6, $7, $8) returning id::text",
             name, category, street, postal, city, phone, email, website)
    if demo:
        ex("insert into prospect_demos (prospect_id, kind, title, html) values ($1::uuid, 'site', 'Demo', $2)",
           pid, "<!DOCTYPE html><html><body><h1>Demo</h1></body></html>")
    return pid


def rec_of(d, pid):
    return next(r for r in d["recipients"] if r["prospect_id"] == pid)


class FakeMail:
    def __init__(self):
        self.sent = []

    async def send(self, **kw):
        return await self.send_status(**kw) == mailer.SENT

    async def send_status(self, **kw):
        self.sent.append(kw)
        return mailer.SENT


REAL = (mailer.send, mailer.send_status, mailer.configured)


def use_mail(fake):
    mailer.send, mailer.send_status = fake.send, fake.send_status
    mailer.configured = lambda: True


def no_mail():
    mailer.send, mailer.send_status, mailer.configured = REAL


with TestClient(entry.app) as c:
    print("\n── accounts ──")
    owner, other = mail("owner"), mail("other")
    for m in (owner, other):
        check(register(c, m).status_code == 201, f"{m.split('@')[0]} signed up")
    ex("update users set role = 'admin' where email = $1", owner)
    login(c, other)
    check(c.post("/api/auth/onboarding", json=onboarding_body(company_name=f"Fremdbetrieb {PID}")).status_code < 400,
          "a second, unrelated business is onboarded")
    login(c, owner)
    r = c.put(f"{API}/settings", json={"sender_name": "Max Muster", "sender_company": "Muster Web",
                                       "sender_address": "Musterweg 1\n1010 Wien",
                                       "sender_email": f"absender-{PID}@{DOM}"})
    check(r.status_code == 200, "campaign sender saved")

    pa = prospect(f"Malerei Alpha {PID}", phone="+43 1 555 0101", email=f"alpha-{PID}@alpha-{DOM}",
                  website="https://www.alpha-handover.example.com")
    pb = prospect(f"Malerei Beta {PID}", postal="1200", phone="+43 1 555 0202")
    pz = prospect(f"Unverknüpft Zeta {PID}", demo=True)

    print("\n── campaign: two letters on the same day ──")
    r = c.post(API, json={"name": f"Übergabe {PID}", "country": "AT", "prospect_ids": [pa, pb]})
    check(r.status_code == 201, f"campaign created ({r.status_code})")
    cid = r.json()["campaign"]["id"]
    tpl = {t["std_key"]: t["id"] for t in c.get(f"{API}/templates").json()["templates"] if t.get("std_key")}
    steps = [{"day_offset": 0, "channel": "letter", "template_id": tpl["letter_a"], "audience": "all"},
             {"day_offset": 0, "channel": "postcard", "template_id": tpl["postcard"], "audience": "all"}]
    r = c.put(f"{API}/{cid}/steps", json={"steps": steps})
    check(r.status_code == 200 and len(r.json()["steps"]) == 2, f"two printed steps ({r.status_code} {r.text[:120]})")
    r = c.post(f"{API}/{cid}/start", json={})
    check(r.status_code == 200 and r.json()["campaign"]["status"] == "running", f"started ({r.status_code} {r.text[:160]})")
    d = r.json()
    ra, rb = rec_of(d, pa), rec_of(d, pb)
    check(ra["steps"]["1"]["state"] == "due" and rb["steps"]["1"]["state"] == "due", "the letter is due for both")
    r = c.post(f"{API}/{cid}/steps/1/printed", json={"recipient_ids": [ra["id"], rb["id"]]})
    check(r.status_code == 200 and r.json()["printed"]["marked"] == 2, "both letters marked sent")

    print("\n── returned letter (Rücklauf) ──")
    login(c, other)
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/events", json={"kind": "returned", "body": "unbekannt verzogen"})
    check(r.status_code == 403, f"a business account cannot log a returned letter ({r.status_code})")
    login(c, owner)
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/events", json={"kind": "returned", "body": "unbekannt verzogen"})
    check(r.status_code == 200, f"the owner logs the returned letter ({r.status_code} {r.text[:120]})")
    d = r.json()
    ra, rb = rec_of(d, pa), rec_of(d, pb)
    check(ra["steps"]["2"] == {"state": "skip", "reason": "letter_returned"},
          f"the postcard stops for that business, with the reason ({ra['steps']['2']})")
    check(ra["letter_returned_at"] and "unbekannt verzogen" in (ra["letter_returned_note"] or ""),
          "the file says when and why")
    check(rb["steps"]["2"]["state"] == "due", f"the other business still gets its postcard ({rb['steps']['2']})")
    page = c.get(f"{API}/{cid}/print", params={"step": 2}).text
    check(page.count('<section class="card">') == 1 and f"Malerei Beta {PID}" in page
          and f"Malerei Alpha {PID}" not in page, "the print batch leaves the returned business out")
    r = c.post(f"{API}/{cid}/steps/2/printed", json={"recipient_ids": [ra["id"], rb["id"]]})
    pr = r.json()["printed"]
    check(pr["marked"] == 1 and [x["reason"] for x in pr["refused"]] == ["letter_returned"],
          f"marking it sent is refused for the returned business only ({pr})")
    act = qv("select count(*) from prospect_activities where prospect_id = $1::uuid and outcome = 'campaign_returned'", pa)
    check(act == 1, "the returned letter is on the prospect's timeline")

    r = c.post(API, json={"name": f"Nächster Lauf {PID}", "country": "AT", "prospect_ids": [pa]})
    cid2 = r.json()["campaign"]["id"]
    c.put(f"{API}/{cid2}/steps", json={"steps": steps[:1]})
    d2 = c.post(f"{API}/{cid2}/start", json={}).json()
    r2 = rec_of(d2, pa)
    check(r2["steps"]["1"]["reason"] == "letter_returned" and "letter_returned" in r2["ready"]["hints"],
          f"a later campaign does not write to the returned address either ({r2['steps']['1']})")
    r = c.patch(f"/api/prospector/{pa}", json={"city": "Wien"})
    check(qv("select letter_returned_at is not null from prospects where id = $1::uuid", pa),
          "saving the same address is not a correction")
    r = c.patch(f"/api/prospector/{pa}", json={"street": "Neue Gasse 7"})
    check(r.status_code == 200 and r.json()["prospect"]["letter_returned_at"] is None,
          f"correcting the address clears it ({r.status_code})")
    r2 = rec_of(c.get(f"{API}/{cid2}").json(), pa)
    check(r2["steps"]["1"]["state"] == "due", f"and the letter goes out again ({r2['steps']['1']})")
    c.post(f"{API}/{cid2}/finish")

    print("\n── invite from the campaign file ──")
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite")
    check(r.status_code == 409, f"no invite before the business showed interest ({r.status_code})")
    c.patch(f"{API}/{cid}/recipients/{ra['id']}", json={"state": "callback"})
    login(c, other)
    for path in ("invite", "invite/send"):
        r = c.post(f"{API}/{cid}/recipients/{ra['id']}/{path}")
        check(r.status_code == 403, f"a business account: 403 on {path} ({r.status_code})")
    c.cookies.clear()
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite")
    check(r.status_code == 401, f"without a session: 401 ({r.status_code})")
    login(c, owner)
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite/send")
    check(r.status_code == 409 and r.json()["detail"]["code"] == "no_consent_address",
          f"'Einladung senden' needs an address with consent ({r.status_code})")
    form_mail = f"chef-{PID}@alpha-{DOM}"
    ex("update prospects set consent_email_at = now(), email_consent_address = $2 where id = $1::uuid", pa, form_mail)
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite/send")
    check(r.status_code == 503 and r.json()["detail"]["code"] == "mail_off",
          f"and a mail service ({r.status_code})")
    fake = FakeMail()
    use_mail(fake)
    try:
        r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite/send")
    finally:
        no_mail()
    check(r.status_code == 200 and r.json()["sent"] is True and r.json()["to"] == form_mail,
          f"the invite is e-mailed ({r.status_code} {r.text[:120]})")
    check(len(fake.sent) == 1 and fake.sent[0]["to"] == form_mail and r.json()["url"] in fake.sent[0]["text"]
          and fake.sent[0].get("reply_to") == f"absender-{PID}@{DOM}",
          "to the consented address, with the link, Reply-To the campaign sender")
    check("/v/" in fake.sent[0]["text"] and "€" not in fake.sent[0]["text"],
          "with the objection link and without a price")
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite")
    check(r.status_code == 200 and "/auth?invite=" in r.json()["url"], "'Einladungslink kopieren' makes a fresh link")
    token = r.json()["url"].split("invite=")[1]
    p = q1("select invite_campaign_id::text as cid, invite_created_at from prospects where id = $1::uuid", pa)
    check(p["cid"] == cid and p["invite_created_at"], "the invite remembers its campaign and date")
    acts = c.portal.call(pg.fetch, "select outcome, body from prospect_activities where prospect_id = $1::uuid "
                         "and outcome in ('invite', 'invite_sent') order by created_at", pa)
    check(len(acts) >= 3 and all("campaign" in a["body"] or "K-" in a["body"] for a in acts),
          f"every invite is on the prospect's timeline with the campaign ({[a['body'][:40] for a in acts]})")
    check(qv("select count(*) from campaign_events where recipient_id = $1::uuid and outcome in ('invite', 'invite_sent')",
             ra["id"]) == 2, "and in the campaign log (one sent, one copied)")

    print("\n── sign-up with the invite ──")
    ea = mail("alpha")
    r = register(c, ea, invite=token)
    check(r.status_code == 201 and r.json().get("invite_status") == "linked", f"signed up and linked ({r.status_code})")
    uid_a = r.json()["id"]
    p = q1("select user_id::text as u, status from prospects where id = $1::uuid", pa)
    check(p["u"] == uid_a and p["status"] == "customer", f"the prospect is linked and a customer ({p['status']})")
    check(qv("select state from campaign_recipients where id = $1::uuid", ra["id"]) == "customer",
          "its campaign row ends as customer")
    h = q1("select campaign_id::text as cid, campaign_code, invite_created_at, demo_id::text as demo "
           "from account_handovers where user_id = $1::uuid", uid_a)
    demo_a = qv("select id::text from prospect_demos where prospect_id = $1::uuid", pa)
    check(h and h["cid"] == cid and h["invite_created_at"] and h["demo"] == demo_a,
          "the account keeps its campaign, invite date and the demo it was shown")

    r = c.get("/api/auth/handover")
    ho = r.json()["handover"]
    check(r.status_code == 200 and ho is not None, "the business reads its pre-fill")
    pf = ho["prefill"]
    check(pf.get("company_name") == f"Malerei Alpha {PID}" and pf.get("address") == "Neue Gasse 7"
          and pf.get("postal_code") == "1100" and pf.get("city") == "Wien" and pf.get("phone") == "+43 1 555 0101"
          and pf.get("website") == "https://www.alpha-handover.example.com",
          f"name, address, postcode, city, phone and website from the prospect ({pf})")
    check(set(pf) <= {"company_name", "address", "postal_code", "city", "country", "phone", "website"},
          f"and nothing else: no tax, legal or bank field ({sorted(pf)})")
    check(ho["trades"] == ["maler"] and ho["categories"] == ["painting"], f"the trade from the prospect ({ho['trades']})")
    login(c, other)
    check(c.get("/api/auth/handover").json()["handover"] is None, "another business gets no pre-fill (cross-tenant)")
    c.cookies.clear()
    check(c.get("/api/auth/handover").status_code == 401, "without a session: 401")

    print("\n── onboarding: confirm or edit, trade waits for the admin ──")
    login(c, ea)
    r = c.post("/api/auth/onboarding", json=onboarding_body(
        company_name=f"Malerei Alpha GmbH {PID}", address="Neue Gasse 7", postal_code="1100", city="Wien",
        phone="+43 1 555 0101", website="https://www.alpha-handover.example.com",
        trades=["painting", "tiling"]))
    check(r.status_code < 400, f"onboarding finished ({r.status_code} {r.text[:160]})")
    pro = q1("select p.id::text as id, p.enabled_trades, p.service_categories, p.website, p.vat_id, p.tax_number, "
             "p.bank_iban from pro_profiles p where p.user_id = $1::uuid", uid_a)
    check(list(pro["enabled_trades"]) == ["fliesen"], f"only the business's own trade is on ({pro['enabled_trades']})")
    check("painting" not in (pro["service_categories"] or []), "the profile does not name the waiting trade yet")
    check(pro["website"] == "https://www.alpha-handover.example.com", "the website is stored on the business")
    check(pro["vat_id"] is None and pro["tax_number"] is None and pro["bank_iban"] is None,
          "no tax or bank field was filled from the prospect")
    res = qv("select result from account_handovers where user_id = $1::uuid", uid_a)
    import json as _json
    res = _json.loads(res) if isinstance(res, str) else res
    check(res["company_name"] == "edited" and res["address"] == "accepted" and res["website"] == "accepted",
          f"what the business did with each field is recorded ({res})")
    check(res["trades"]["pending"] == ["maler"] and res["trades"]["own"] == ["fliesen"], "and the trades")
    req = q1("select id::text as id, status, source, requested_trades, current_trades, licence_ref "
             "from trade_change_requests where pro_id = $1::uuid", pro["id"])
    check(req and req["status"] == "pending" and req["source"] == "invite"
          and sorted(req["requested_trades"]) == ["fliesen", "maler"] and list(req["current_trades"]) == ["fliesen"],
          f"a pending request from the invite in the approval flow ({req and dict(req)})")
    t = c.get("/api/profile/trades").json()
    check(t["pending"] and t["pending"]["id"] == req["id"] and "maler" not in t["enabled"],
          "the business sees it waiting")
    r = c.post("/api/profile/trades/initial", json={"trades": ["maler"]})
    check(r.status_code == 409, f"and cannot switch it on itself ({r.status_code})")
    r = c.post(f"/api/admin/trade-requests/{req['id']}/decide", json={"approve": True})
    check(r.status_code == 403, f"nor approve it ({r.status_code})")
    r = c.get(f"/api/admin/users/{uid_a}/handover")
    check(r.status_code == 403, f"nor read the admin view ({r.status_code})")
    r = c.post("/api/auth/onboarding", json=onboarding_body())
    check(r.status_code == 400, "onboarding cannot be run again")

    login(c, other)
    t = c.get("/api/profile/trades").json()
    check(not t["pending"] and all(x["id"] != req["id"] for x in t["requests"]),
          "another business does not see the request (cross-tenant)")
    r = c.delete(f"/api/profile/trade-requests/{req['id']}")
    check(r.status_code == 404, f"nor withdraw it ({r.status_code})")

    print("\n── admin: where the business came from, confirm the trade ──")
    login(c, owner)
    lst = c.get("/api/admin/trade-requests").json()["requests"]
    mine = next((x for x in lst if x["id"] == req["id"]), None)
    check(mine and mine["source"] == "invite" and mine["licence_url"] is None,
          "the admin sees the request marked as from the invite")
    r = c.get(f"/api/admin/users/{uid_a}/handover")
    av = r.json()["handover"]
    check(r.status_code == 200 and av["campaign"]["id"] == cid and av["invite_created_at"] and av["linked_at"],
          "the admin view names the campaign, the invite date and the link")
    check(av["prospect"]["id"] == pa and av["demo"]["id"] == demo_a and av["demo"]["kept"] is True,
          "the prospect and its kept demo")
    check(av["prefill"]["company_name"] == f"Malerei Alpha {PID}" and av["result"]["company_name"] == "edited",
          "the pre-fill and what was accepted")
    check(av["trade_request"]["status"] == "pending", "and the trade still waiting")
    check(c.get(f"/api/admin/users/{qv('select id::text from users where email = $1', other)}/handover")
          .json()["handover"] is None, "a business without an invite has no origin")
    check(c.get("/api/admin/users/not-a-uuid/handover").json()["handover"] is None, "a malformed id is no origin")
    r = c.post(f"/api/admin/trade-requests/{req['id']}/decide", json={"approve": True})
    check(r.status_code == 200, f"the admin confirms the trade ({r.status_code})")
    en = qv("select enabled_trades from pro_profiles where id = $1::uuid", pro["id"])
    check(sorted(en) == ["fliesen", "maler"], f"now it is switched on ({en})")

    print("\n── the purge keeps the linked prospect's demo ──")
    ex("update prospect_demos set delete_after = current_date - 5 where prospect_id = any($1::uuid[])", [pa, pz])
    res = c.portal.call(cron_jobs._prospect_purge, 30.0)
    check(res.get("prospect_demos_deleted", 0) >= 1, f"the purge ran ({res})")
    check(qv("select count(*) from prospect_demos where prospect_id = $1::uuid", pa) == 1,
          "the customer's demo is kept")
    check(qv("select count(*) from prospect_demos where prospect_id = $1::uuid", pz) == 0,
          "an unlinked prospect's old demo is deleted")
    check(qv("select demo_id::text from account_handovers where user_id = $1::uuid", uid_a) == demo_a,
          "the account still points at the demo")
    login(c, owner)
    ra2 = rec_of(c.get(f"{API}/{cid}").json(), pa)
    check(ra2["demo_id"] == demo_a, "the campaign file still shows the customer's preview")

    print("\n── an invite from the Prospector, without a campaign ──")
    pc = prospect(f"Malerei Gamma {PID}", category="werbetechnik")
    r = c.post(f"/api/prospector/{pc}/invite")
    tok_c = r.json()["url"].split("invite=")[1]
    r = register(c, mail("gamma"), invite=tok_c)
    uid_c = r.json()["id"]
    h = q1("select campaign_id, prefill, trades from account_handovers where user_id = $1::uuid", uid_c)
    check(h and h["campaign_id"] is None and list(h["trades"]) == [],
          "no campaign, and a category without a calculator offers no trade")
    r = c.post("/api/auth/onboarding", json=onboarding_body(company_name=f"Werbetechnik Gamma {PID}"))
    pro_c = q1("select id::text as id, enabled_trades from pro_profiles where user_id = $1::uuid", uid_c)
    check(list(pro_c["enabled_trades"]) == ["maler"]
          and qv("select count(*) from trade_change_requests where pro_id = $1::uuid", pro_c["id"]) == 0,
          "a trade the business picked itself is switched on as usual")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
