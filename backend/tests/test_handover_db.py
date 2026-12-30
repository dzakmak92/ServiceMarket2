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
7. Review fixes: an open invite is replaced only when the owner confirms
   (409 invite_open first, the mailed link keeps working until then); the
   send follows the campaign e-mail rules (switch, re-check, no repeat within
   minutes, no "wie besprochen"); other campaigns of the business only end;
   the admins are told about the waiting trade and the first trade choice in
   Settings cannot skip it; per-field confirmation; the website can be
   corrected; a returned letter can be taken back and a country change
   clears it; the public preview closes after 60 days for a kept demo; the
   handover is in the Art. 15 export and goes with an Art. 17 erasure of the
   prospect or of the account.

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
os.environ["CAMPAIGN_MAIL_FROM"] = "Kampagne <versand@handover-local.example.com>"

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

    print("\n── Rücklauf zurücknehmen, and a country change ──")
    r = c.post(f"{API}/{cid}/recipients/{rb['id']}/events", json={"kind": "returned", "body": "irrtümlich"})
    check(rec_of(r.json(), pb)["letter_returned_at"], "a returned letter entered for the wrong business")
    login(c, other)
    r = c.delete(f"/api/prospector/{pb}/letter-returned")
    check(r.status_code == 403, f"a business account cannot take it back ({r.status_code})")
    login(c, owner)
    r = c.delete(f"/api/prospector/{pb}/letter-returned")
    check(r.status_code == 200 and r.json()["prospect"]["letter_returned_at"] is None,
          f"the owner takes it back without changing the address ({r.status_code})")
    check(qv("select street from prospects where id = $1::uuid", pb) == "Hauptstraße 1", "the address is unchanged")
    check(qv("select count(*) from prospect_activities where prospect_id = $1::uuid "
             "and outcome = 'letter_returned_undone'", pb) == 1, "taking it back is on the timeline")
    rbb = rec_of(c.get(f"{API}/{cid}").json(), pb)
    check("letter_returned" not in rbb["ready"]["hints"] and rbb["steps"]["2"].get("reason") != "letter_returned",
          f"and post goes out to it again ({rbb['steps']['2']})")
    check(c.delete(f"/api/prospector/{pb}/letter-returned").status_code == 409, "nothing to take back twice")
    check(c.delete("/api/prospector/00000000-0000-0000-0000-000000000000/letter-returned").status_code == 404,
          "an unknown business: 404")
    pd = prospect(f"Land Delta {PID}", demo=False)
    ex("update prospects set letter_returned_at = now(), letter_returned_note = 'x' where id = $1::uuid", pd)
    r = c.patch(f"/api/prospector/{pd}", json={"country": "DE"})
    check(r.status_code == 200 and r.json()["prospect"]["letter_returned_at"] is None,
          f"correcting the country also clears it ({r.status_code})")
    check(qv("select count(*) from prospect_activities where prospect_id = $1::uuid "
             "and outcome = 'letter_returned_cleared'", pd) == 1, "with the reason on the timeline")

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
    check(r.status_code == 409 and r.json()["detail"]["code"] == "optin_pending",
          f"a consent not yet confirmed through its link sends nothing (double opt-in) ({r.status_code})")
    ex("update prospects set email_optin_confirmed_at = now() where id = $1::uuid", pa)
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite/send")
    check(r.status_code == 409 and r.json()["detail"]["code"] == "email_off",
          f"and the owner's switch 'E-Mail-Versand für Kampagnen' ({r.status_code})")
    check(c.put(f"{API}/settings", json={"email_enabled": True}).status_code == 200, "the owner switches it on")
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite/send")
    check(r.status_code == 503 and r.json()["detail"]["code"] == "mail_off",
          f"and a mail service ({r.status_code})")
    check(qv("select invite_hash from prospects where id = $1::uuid", pa) is None, "a refused send makes no link")
    fake = FakeMail()
    use_mail(fake)
    try:
        # The re-check right before the send (objection, consent address,
        # block list), the same one every campaign e-mail passes.
        import routes.campaign_routes as cr
        real_sendable = cr._sendable
        seen = []

        async def refuse(pid, to):
            seen.append((pid, to))
            return False
        cr._sendable = refuse
        try:
            r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite/send")
        finally:
            cr._sendable = real_sendable
        check(r.status_code == 409 and r.json()["detail"]["code"] == "not_sendable" and not fake.sent
              and seen == [(pa, form_mail)],
              f"the send re-checks objection, consent and block list first ({r.status_code})")
        check(qv("select invite_hash from prospects where id = $1::uuid", pa) is None, "and makes no link then")
        r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite/send")
        sent = r.json()
        r2 = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite/send", params={"replace": "true"})
    finally:
        no_mail()
    check(r.status_code == 200 and sent["sent"] is True and sent["to"] == form_mail,
          f"the invite is e-mailed ({r.status_code} {r.text[:120]})")
    check(len(fake.sent) == 1 and fake.sent[0]["to"] == form_mail and sent["url"] in fake.sent[0]["text"]
          and fake.sent[0].get("reply_to") == f"absender-{PID}@{DOM}",
          "to the consented address, with the link, Reply-To the campaign sender")
    check(fake.sent[0].get("sender") == "versand@handover-local.example.com"
          and (fake.sent[0].get("headers") or {}).get("List-Unsubscribe", "").endswith("/stop>"),
          f"from the campaign sender, with List-Unsubscribe ({fake.sent[0].get('sender')})")
    check("/v/" in fake.sent[0]["text"] and "€" not in fake.sent[0]["text"]
          and "besprochen" not in fake.sent[0]["text"],
          "with the objection link, without a price and without claiming a conversation")
    check(r2.status_code == 409 and r2.json()["detail"]["code"] == "invite_recent" and len(fake.sent) == 1,
          f"a second send right after is refused, even confirmed ({r2.status_code})")
    mailed = sent["url"].split("invite=")[1]

    # Copying the link while the mailed invite is open: the owner is asked
    # first, and the mailed link keeps working until the owner confirms.
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite")
    det = r.json().get("detail") if r.status_code == 409 else {}
    check(r.status_code == 409 and det.get("code") == "invite_open" and det.get("expires_at"),
          f"'Einladungslink kopieren' asks before replacing the open invite, with its end date ({r.status_code})")
    check(c.get(f"/api/prospector-open/invite/{mailed}").status_code == 200, "the mailed link still works")
    r = c.post(f"/api/prospector/{pa}/invite")
    check(r.status_code == 409 and r.json()["detail"]["code"] == "invite_open",
          f"the Prospector drawer asks the same ({r.status_code})")
    r = c.post(f"{API}/{cid}/recipients/{ra['id']}/invite", params={"replace": "true"})
    check(r.status_code == 200 and "/auth?invite=" in r.json()["url"], "confirmed: a fresh link")
    token = r.json()["url"].split("invite=")[1]
    check(c.get(f"/api/prospector-open/invite/{mailed}").status_code == 404, "and only then the mailed link stops")
    check(c.get(f"/api/prospector-open/invite/{token}").status_code == 200, "the new one works")
    rr = rec_of(c.get(f"{API}/{cid}").json(), pa)
    check(rr["invite_expires_at"] and rr["invite_created_at"], "the file knows an invite is open (no row button)")
    p = q1("select invite_campaign_id::text as cid, invite_created_at from prospects where id = $1::uuid", pa)
    check(p["cid"] == cid and p["invite_created_at"], "the invite remembers its campaign and date")
    acts = c.portal.call(pg.fetch, "select outcome, body from prospect_activities where prospect_id = $1::uuid "
                         "and outcome in ('invite', 'invite_sent') order by created_at", pa)
    check(len(acts) >= 3 and all("campaign" in a["body"] or "K-" in a["body"] for a in acts),
          f"every invite is on the prospect's timeline with the campaign ({[a['body'][:40] for a in acts]})")
    check(any("no longer works" in a["body"] for a in acts if a["outcome"] == "invite"),
          "and the replacement says the open invite stopped")
    check(qv("select count(*) from campaign_events where recipient_id = $1::uuid and outcome in ('invite', 'invite_sent')",
             ra["id"]) == 2, "and in the campaign log (one sent, one copied)")

    # A draft campaign that never wrote to the business: signing up must not
    # count it there as a contact, an answer or a customer.
    r = c.post(API, json={"name": f"Entwurf {PID}", "country": "AT", "prospect_ids": [pa]})
    cid3 = r.json()["campaign"]["id"]

    print("\n── sign-up with the invite ──")
    r = register(c, mail("alt"), invite=mailed)
    check(r.status_code == 201 and r.json().get("invite_status") == "invalid"
          and qv("select user_id from prospects where id = $1::uuid", pa) is None,
          f"the replaced (mailed) link no longer links an account ({r.json().get('invite_status')})")
    ea = mail("alpha")
    r = register(c, ea, invite=token)
    check(r.status_code == 201 and r.json().get("invite_status") == "linked", f"signed up and linked ({r.status_code})")
    uid_a = r.json()["id"]
    p = q1("select user_id::text as u, status from prospects where id = $1::uuid", pa)
    check(p["u"] == uid_a and p["status"] == "customer", f"the prospect is linked and a customer ({p['status']})")
    row = q1("select state, replied_at from campaign_recipients where id = $1::uuid", ra["id"])
    check(row["state"] == "customer" and row["replied_at"], "its row in the invite's campaign ends as customer")
    for other_cid, what in ((cid2, "a finished campaign"), (cid3, "a draft")):
        row = q1("select state, ended_reason, replied_at from campaign_recipients "
                 "where campaign_id = $1::uuid and prospect_id = $2::uuid", other_cid, pa)
        check(row["state"] == "ended" and row["ended_reason"] == "customer" and row["replied_at"] is None,
              f"in {what} it only ends, without an answer ({dict(row)})")
    login(c, owner)
    f3 = c.get(f"{API}/{cid3}").json()["funnel"]
    check(f3["customer"] == 0 and f3["answered"] == 0 and f3["contacted"] == 0,
          f"the draft's funnel shows no contact, answer or customer ({f3})")
    f1 = c.get(f"{API}/{cid}").json()["funnel"]
    check(f1["customer"] == 1, f"the invite's campaign counts its customer ({f1})")
    login(c, ea)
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
        trades=["painting", "tiling"],
        # The phone is sent back unchanged but was not confirmed field by field.
        prefill_confirmed=["address", "postal_code", "city", "country", "website", "company_name"]))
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
    check(res["phone"] == "unconfirmed", f"a field sent back without its confirmation is not 'accepted' ({res['phone']})")
    check(res["changed_to"] == {"company_name": f"Malerei Alpha GmbH {PID}"}, "and the new value of an edited field")
    check(res["trades"]["pending"] == ["maler"] and res["trades"]["own"] == ["fliesen"], "and the trades")
    req = q1("select id::text as id, status, source, requested_trades, current_trades, licence_ref "
             "from trade_change_requests where pro_id = $1::uuid", pro["id"])
    check(req and req["status"] == "pending" and req["source"] == "invite"
          and sorted(req["requested_trades"]) == ["fliesen", "maler"] and list(req["current_trades"]) == ["fliesen"],
          f"a pending request from the invite in the approval flow ({req and dict(req)})")
    t = c.get("/api/profile/trades").json()
    check(t["pending"] and t["pending"]["id"] == req["id"] and "maler" not in t["enabled"]
          and t["pending"]["source"] == "invite", "the business sees it waiting, marked as from the invite")
    check("Prospector" not in (t["pending"]["note"] or "") and "Einladung" in (t["pending"]["note"] or ""),
          f"in words for the business, without the internal tool ({t['pending']['note']})")
    owner_id = qv("select id::text from users where email = $1", owner)
    note = q1("select title, body, link_to from notifications where user_id = $1::uuid and kind = 'trade_request' "
              "order by created_at desc limit 1", owner_id)
    check(note and "Gewerk bestätigen" in note["title"] and "keine Kalkulation" in note["body"]
          and note["link_to"] == "/admin?tab=trades", f"every admin is told at once ({note and dict(note)})")
    check(qv("select count(*) from notifications where user_id = $1::uuid and kind = 'trade_request'", uid_a) == 0,
          "the business itself gets no admin notice")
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
    rra = rec_of(c.get(f"{API}/{cid}").json(), pa)
    check(rra["handover"] and rra["handover"]["trade_status"] == "pending" and rra["handover"]["onboarded"],
          f"the campaign file shows the account and its waiting trade ({rra['handover']})")
    check(c.get(f"/api/admin/users/{uid_a}/handover").json()["linked_prospect"]["id"] == pa,
          "the admin view also names the linked prospect")
    r = c.post(f"/api/admin/trade-requests/{req['id']}/decide", json={"approve": True})
    check(r.status_code == 200, f"the admin confirms the trade ({r.status_code})")
    en = qv("select enabled_trades from pro_profiles where id = $1::uuid", pro["id"])
    check(sorted(en) == ["fliesen", "maler"], f"now it is switched on ({en})")
    told = q1("select title, body from notifications where user_id = $1::uuid and kind = 'trade_request' "
              "order by created_at desc limit 1", uid_a)
    check(told and told["title"] == "Gewerk bestätigt" and "aus Ihrer Einladung" in told["body"]
          and "Antrag" not in told["body"], f"the business is told in words for an invite ({told and dict(told)})")

    print("\n── the website: corrected or removed later in Settings ──")
    login(c, ea)
    r = c.patch("/api/profile/pro", json={"website": "kein web"})
    check(r.status_code == 422, f"the same rule as at onboarding ({r.status_code})")
    r = c.patch("/api/profile/pro", json={"website": "www.alpha-neu.example.com"})
    check(r.status_code == 200 and r.json()["website"] == "www.alpha-neu.example.com", "the business corrects it")
    login(c, other)
    c.patch("/api/profile/pro", json={"website": "www.fremd.example.com"})
    check(qv("select website from pro_profiles where user_id = $1::uuid", uid_a) == "www.alpha-neu.example.com",
          "another business changes only its own (cross-tenant)")
    login(c, ea)
    r = c.patch("/api/profile/pro", json={"website": ""})
    check(r.status_code == 200 and r.json()["website"] is None, "and can remove it")
    c.patch("/api/profile/pro", json={"website": "www.alpha-neu.example.com"})
    login(c, owner)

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
    check(ra2["demo_id"] == demo_a and ra2["demo_kept"] is True and ra2["demo_until"] is None,
          f"the campaign file still shows the customer's preview, kept and without a past end date "
          f"({ra2['demo_kept']}, {ra2['demo_until']})")
    c.cookies.clear()
    r = c.get(f"/api/campaign-open/{ra2['code']}", params={"peek": "true"})
    check(r.status_code == 200 and r.json()["demo"] is False and r.json()["valid_until"] is None,
          f"the public page no longer offers it after its 60 days ({r.status_code} {r.text[:80]})")
    check(c.get(f"/api/campaign-open/{ra2['code']}/demo").status_code in (404, 410),
          "and its public demo link is closed")
    login(c, owner)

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

    print("\n── the first trade choice in Settings cannot skip the admin ──")
    pe = prospect(f"Malerei Epsilon {PID}", postal="1200")
    login(c, owner)
    tok_e = c.post(f"/api/prospector/{pe}/invite").json()["url"].split("invite=")[1]
    ee = mail("epsilon")
    r = register(c, ee, invite=tok_e)
    uid_e = r.json()["id"]
    r = c.post("/api/auth/onboarding", json=onboarding_body(company_name=f"Malerei Epsilon {PID}", trades=[]))
    check(r.status_code < 400, f"onboarding without a trade ({r.status_code} {r.text[:120]})")
    pro_e = q1("select id::text as id, enabled_trades from pro_profiles where user_id = $1::uuid", uid_e)
    check(pro_e["enabled_trades"] is None, "no trade chosen yet")
    n_before = qv("select count(*) from notifications where user_id = $1::uuid and kind = 'trade_request'", owner_id)
    r = c.post("/api/profile/trades/initial", json={"trades": ["maler", "fliesen"]})
    check(r.status_code == 200 and r.json()["enabled"] == ["fliesen"] and r.json()["pending"]
          and r.json()["pending"]["source"] == "invite",
          f"the invite's trade goes to the admin, the own one is on ({r.status_code} {r.text[:160]})")
    req_e = q1("select requested_trades, current_trades from trade_change_requests where pro_id = $1::uuid "
               "and source = 'invite' and status = 'pending'", pro_e["id"])
    check(req_e and sorted(req_e["requested_trades"]) == ["fliesen", "maler"], "as a request from the invite")
    check(qv("select count(*) from notifications where user_id = $1::uuid and kind = 'trade_request'", owner_id)
          == n_before + 1, "and the admins are told")
    check(c.post("/api/profile/trades/initial", json={"trades": ["maler"]}).status_code == 409,
          "a second first choice is refused")

    print("\n── GDPR: export, erasure of the prospect, erasure of the account ──")
    from repositories import privacy
    data = c.portal.call(privacy.export, {"id": uid_a})["data"]
    hx = data.get("account_handover") or []
    as_dict = (lambda v: __import__("json").loads(v) if isinstance(v, str) else (v or {}))
    check(len(hx) == 1 and as_dict(hx[0]["prefill"]).get("company_name") == f"Malerei Alpha {PID}"
          and as_dict(hx[0]["result"]).get("address") == "accepted",
          f"the Art. 15 export holds the pre-fill and what was done with it ({str(hx)[:160]})")
    check(not c.portal.call(privacy.export, {"id": qv("select id::text from users where email = $1", other)})
          ["data"].get("account_handover"), "another account's export does not (cross-tenant)")
    login(c, owner)
    r = c.request("DELETE", f"/api/prospector/{pe}", json={"reason": "Löschung auf Wunsch (Test)"})
    check(r.status_code == 200, f"the prospect is erased (Art. 17) ({r.status_code} {r.text[:120]})")
    h = q1("select prefill, prospect_ref, prospect_id from account_handovers where user_id = $1::uuid", uid_e)
    pre = h["prefill"] if isinstance(h["prefill"], dict) else __import__("json").loads(h["prefill"])
    check(pre == {} and h["prospect_ref"] is None and h["prospect_id"] is None,
          f"the pre-fill copied from it goes with it ({pre}, {h['prospect_ref']})")
    check(qv("select count(*) from account_handovers where user_id = $1::uuid", uid_a) == 1,
          "another account's handover is untouched")
    ex("update pro_profiles set website = 'www.gamma.example.com' where user_id = $1::uuid", uid_c)
    ex("update users set deletion_scheduled_for = now() - interval '1 minute' where id = $1::uuid", uid_c)
    out = c.portal.call(privacy.purge_due)
    check(uid_c in out["user_ids"], f"the account is erased ({out})")
    check(qv("select count(*) from account_handovers where user_id = $1::uuid", uid_c) == 0,
          "its handover row goes (the users row is only anonymised, so no cascade would)")
    check(qv("select website from pro_profiles where user_id = $1::uuid", uid_c) is None, "and its website")
    check(qv("select count(*) from account_handovers where user_id = $1::uuid", uid_a) == 1,
          "other accounts keep theirs")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
