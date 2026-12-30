"""Speed to lead (go-live W2, migration 100) through the real routes and a
real database.

    DATABASE_URL=postgresql://... python backend/tests/test_speed_to_lead_db.py

Mail is captured, never sent (services.mailer.send_status is replaced).

1. E-mail confirmation: sign-up mails a link; only the token's hash is
   stored; the link expires, works once, spends the other open links, and
   does not verify an account whose address changed; "erneut senden" is
   limited per account; admins and verified accounts are not asked.
2. Until confirmed, enquiry mails to the business carry no personal data
   (the in-app notice does); once confirmed they do.
3. The enquirer's confirmation: sent for a lead (Reply-To the business only
   once confirmed, no free text repeated, the shown price only), not for a
   held enquiry, not for spam or the honeypot, at most 3 a day per
   recipient across businesses.
4. Switching the widget on needs a confirmed address, a verified licence and
   confirmed rates (contact form: the address only); a running widget is
   not switched off when its licence is rejected later, and is listed for
   the admin instead.
5. Cross-tenant: confirm-rates, clearance, the admin list, verification
   tokens and the confirmation counter belong to one business each.
6. The daily purge removes old tokens and counter rows.
7. Review fixes: "Preise bestätigt" needs an hourly rate and is cleared
   when the hourly rate or a typed rate changes; mails about quotes,
   Nachträge and Abnahmen still reach an unconfirmed address, without
   personal data; the resend limit holds under parallel requests; two
   parallel widget saves cannot switch on a price-showing widget without
   clearance; a link for an ADMIN_EMAILS address needs that account's
   session; a link opened again answers "already confirmed".
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
OWNER = f"stl-owner-{PID}@stl-local.example.com"
os.environ.setdefault("JWT_SECRET", "stl-local-only-not-a-secret")
os.environ["REGISTRATION_MODE"] = "open"
os.environ["REGISTER_MAX_PER_IP"] = "0"
ADM2 = f"stl-adm2-{PID}@stl-local.example.com"
os.environ["ADMIN_EMAILS"] = f"{OWNER},{ADM2}"
os.environ["FRONTEND_URL"] = "https://app.stl.test"
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ.pop("RESEND_API_KEY", None)
os.environ.pop("SMTP_HOST", None)

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import mailer  # noqa: E402

PW = "Sichergenug!23"
fails: list[str] = []
OUTBOX: list[dict] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


async def _capture(*, to, subject, text, reply_to=None, idempotency_key=None):
    OUTBOX.append({"to": to, "subject": subject, "text": text,
                   "reply_to": mailer.clean_reply_to(reply_to)})
    return mailer.SENT


mailer.send_status = _capture
mailer.configured = lambda: True


def mails_to(addr):
    return [m for m in OUTBOX if m["to"] == addr]


def token_from(mail):
    m = re.search(r"/verify\?token=([A-Za-z0-9_\-]+)", mail["text"])
    return m.group(1) if m else None


def login(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code < 400, r.text[:200]


def signup(c, tag, trade="painting"):
    email = f"stl-{tag}-{PID}@stl-local.example.com"
    c.cookies.clear()
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"Inhaber {tag}",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code == 201, r.text[:200]
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": f"Inhaber {tag}", "company_name": f"Betrieb {tag} {PID}", "lang": "de",
        "trades": [trade]})
    assert r.status_code < 400, r.text[:200]
    return email


def ex(sql, *a):
    return c.portal.call(pg.execute, sql, *a)


def q1(sql, *a):
    return c.portal.call(pg.fetchrow, sql, *a)


def val(sql, *a):
    return c.portal.call(pg.fetchval, sql, *a)


def pro_of(email):
    return val("select p.id::text from pro_profiles p join users u on u.id = p.user_id "
               "where u.email = $1", email)


_ip = [0]


def pub_post(c, key, path, body, origin):
    _ip[0] += 1
    return c.post(f"/api/site-open/{key}/{path}", content=json.dumps(body),
                  headers={"Origin": origin, "Content-Type": "text/plain;charset=UTF-8",
                           "X-Forwarded-For": f"198.51.100.{_ip[0] % 250 + 1}"})


def contact_body(name="Anna Muster", email=f"anna-{PID}@kunde.example", message="Bitte um Rückruf."):
    return {"submission_id": str(uuid.uuid4()), "name": name, "email": email, "zip": "1100",
            "message": message, "consent": True, "website": ""}


def review_fixes(c):
    import asyncio

    from auth import load_user
    from routes import calculator_routes as cr
    from services import email_verification, enquirer_confirmation as ec
    from services import estimator as E

    print("\n── 7a. Preise bestätigt follows the prices ──")
    r_ = signup(c, "rates")
    pro_r = pro_of(r_)
    c.patch("/api/profile/pro", json={"hourly_rate": 50})
    r = c.post("/api/calculator/confirm-rates")
    check(r.status_code == 200 and r.json()["clearance"]["rates_confirmed_at"], "confirmed with an hourly rate")
    c.patch("/api/profile/pro", json={"business_name": f"Rates {PID}"})
    check(val("select rates_confirmed_at from pro_profiles where id = $1", pro_r) is not None,
          "an unrelated profile edit keeps the confirmation")
    c.patch("/api/profile/pro", json={"hourly_rate": 50})
    check(val("select rates_confirmed_at from pro_profiles where id = $1", pro_r) is not None,
          "saving the same hourly rate keeps it")
    c.patch("/api/profile/pro", json={"hourly_rate": 64})
    s_ = c.get("/api/calculator").json()
    check(val("select rates_confirmed_at from pro_profiles where id = $1", pro_r) is None
          and "rates" in s_["clearance_missing"], "a new hourly rate clears 'Preise bestätigt'")
    c.post("/api/calculator/confirm-rates")
    ex("insert into pro_rates (pro_id, key, label, unit, amount, is_manual) "
       "values ($1, 'maler.learned', 'gelernt', 'm2', 9, false)", pro_r)
    check(val("select rates_confirmed_at from pro_profiles where id = $1", pro_r) is not None,
          "a rate learnt from an accepted quote does not clear it")
    r = c.put("/api/profile/pro/rates", json={"key": "maler.innenanstrich.streichen", "amount": 12.5})
    check(r.status_code < 400 and val("select rates_confirmed_at from pro_profiles where id = $1", pro_r) is None,
          f"a rate typed by the business clears it ({r.status_code})")
    c.post("/api/calculator/confirm-rates")
    r = c.delete("/api/profile/pro/rates/maler.innenanstrich.streichen")
    check(r.status_code == 200 and val("select rates_confirmed_at from pro_profiles where id = $1", pro_r) is None,
          "removing a typed rate clears it too")
    # A running widget whose prices changed is listed for the admin, not switched off.
    site_r = f"https://stl-r-{PID}.test"
    ex("update users set is_email_verified = true where email = $1", r_)
    ex("update pro_profiles set licence_status = 'verified', plan = 'team_plus', plan_status = 'active' "
       "where id = $1", pro_r)
    c.post("/api/calculator/confirm-rates")
    r = c.put("/api/calculator", json={"allowed_origins": [site_r], "privacy_url": f"{site_r}/ds", "enabled": True})
    check(r.status_code == 200 and r.json()["enabled"], f"switched on ({r.status_code} {r.text[:160]})")
    c.patch("/api/profile/pro", json={"hourly_rate": 70})
    login(c, OWNER)
    flags = {f["pro_id"]: f for f in c.get("/api/admin/widget-flags").json()["flags"]}
    check(pro_r in flags and flags[pro_r]["missing"] == ["rates"]
          and val("select enabled from website_calculators where pro_id = $1", pro_r) is True,
          "prices changed under a running widget: still on, flagged for the admin")

    print("\n── 7b. quote, Nachtrag and Abnahme mails reach an unconfirmed address ──")
    qo = signup(c, "quote")
    pro_q = pro_of(qo)
    qkey = next(q["key"] for q in E.survey("maler.innenanstrich")["form"] if q.get("is_quantity"))
    cust = c.post("/api/customers", json={
        "name": "Paula Privat", "address": "Probeweg 9", "postal_code": "1010", "city": "Wien",
        "country": "AT", "email": f"paula-{PID}@kunde.example", "force": True}).json()
    cid = (cust.get("customer") or cust)["id"]
    r = c.post("/api/estimate/quote/multi", json={
        "positions": [{"job_key": "maler.innenanstrich", "answers": {qkey: "40"}}], "customer_id": cid})
    check(r.status_code == 201, f"a quote ({r.status_code} {r.text[:160]})")
    qid = r.json()["quotes"][0]["id"]
    tok = c.post(f"/api/quotes/{qid}/send").json().get("share_token")
    number = val("select quote_number from quotes where id = $1", qid)
    OUTBOX.clear()
    c.cookies.clear()
    pq = next(x for x in c.get(f"/api/portal/{tok}").json()["quotes"] if x["id"] == qid)
    r = c.post(f"/api/portal/{tok}/quotes/{qid}/accept", json={"name": "Paula Privat", "version": pq["version"]})
    check(r.status_code == 200, f"the customer accepts in the portal ({r.status_code} {r.text[:160]})")
    to_q = mails_to(qo)
    check(val("select is_email_verified from users where email = $1", qo) is False and len(to_q) == 1,
          f"the unconfirmed business still gets a mail ({len(to_q)})")
    if to_q:
        t = to_q[0]["subject"] + to_q[0]["text"]
        check(f"Angebot {number} angenommen" in to_q[0]["subject"] and "Paula" not in t and "€" not in t,
              "'Angebot … angenommen', without the customer's name or the amount")
    note = q1("select n.body from notifications n join users u on u.id = n.user_id "
              "where u.email = $1 and n.kind = 'quote_accepted'", qo)
    check(note is not None and "€" in note["body"], "the in-app notice has the details")
    from routes import pm_pg_routes  # noqa: F401  (the same rule, by the same helper)
    from services.notify import notify_pro
    OUTBOX.clear()
    out = c.portal.call(lambda: notify_pro(pro_q, kind="abnahme_signed", title="Abnahme unterschrieben: Bad Privat",
                                           body="Paula Privat hat die Abnahme bestätigt."))
    check(out["mailed"] and out["mail_withheld"] and len(mails_to(qo)) == 1
          and "Paula" not in mails_to(qo)[0]["text"], "a kind without its own text gets the neutral mail")

    print("\n── 7c. the resend limit holds under parallel requests ──")
    fl = signup(c, "flood")
    uid = val("select id::text from users where email = $1", fl)
    OUTBOX.clear()

    async def burst():
        return await asyncio.gather(*[
            email_verification.send_link(user_id=uid, email=fl, name="X", base_url="https://app.stl.test")
            for _ in range(15)], return_exceptions=True)
    res = c.portal.call(burst)
    sent = [x for x in res if x == "sent"]
    refused = [x for x in res if isinstance(x, email_verification.TooMany)]
    check(len(sent) == email_verification.MAX_PER_HOUR - 1 and len(refused) == 15 - len(sent),
          f"15 at once: {len(sent)} sent (the sign-up mail used one of {email_verification.MAX_PER_HOUR})")
    check(val("select count(*) from email_verification_tokens where user_id = $1::uuid", uid)
          == email_verification.MAX_PER_HOUR and len(mails_to(fl)) == len(sent), "tokens and mails match")

    print("\n── 7d. two parallel saves cannot bypass the switch-on check ──")
    rc = signup(c, "race")
    pro_c = pro_of(rc)
    ex("update users set is_email_verified = true where email = $1", rc)
    site_c = f"https://stl-c-{PID}.test"
    r = c.put("/api/calculator", json={"allowed_origins": [site_c], "privacy_url": f"{site_c}/ds"})
    check(r.status_code == 200 and r.json()["missing"] == [], "the widget is complete, licence and rates missing")
    user = c.portal.call(load_user, val("select id::text from users where email = $1", rc))
    # The mode change reads the row, then is slow to write (as under load):
    # without the row lock the switch-on reads the same row in between.
    real_update = cr.repo.update

    async def slow_update(pro_id, data):
        if data == {"mode": "calculator"}:
            await asyncio.sleep(0.1)
        return await real_update(pro_id, data)
    cr.repo.update = slow_update
    bad = 0
    for _ in range(40):
        ex("update website_calculators set enabled = false, mode = 'calculator' where pro_id = $1", pro_c)

        async def both():
            async def switch_on():
                await asyncio.sleep(0.02)  # the mode change has read the row by now
                return await cr.put_calculator(cr.CalculatorPatch(mode="contact", enabled=True),
                                               lang="de", user=user)
            return await asyncio.gather(
                cr.put_calculator(cr.CalculatorPatch(mode="calculator"), lang="de", user=user),
                switch_on(), return_exceptions=True)
        c.portal.call(both)
        row = q1("select enabled, mode from website_calculators where pro_id = $1", pro_c)
        if row["enabled"] and row["mode"] != "contact":
            bad += 1
    cr.repo.update = real_update
    check(bad == 0, f"40 rounds: never on with prices and without clearance ({bad} bad)")
    r = c.put("/api/calculator", json={"mode": "calculator", "enabled": True})
    check(r.status_code == 422 and r.json()["detail"]["missing"] == ["licence", "rates"], "a plain switch-on: 422")
    login(c, OWNER)
    check(pro_c not in {f["pro_id"] for f in c.get("/api/admin/widget-flags").json()["flags"]},
          "and nothing to flag")

    print("\n── 7e. an ADMIN_EMAILS address is confirmed only from its own session ──")
    adm = signup(c, "adm2")
    check(adm == ADM2, "an address on ADMIN_EMAILS signs up like any other")
    tok_adm = token_from(mails_to(adm)[-1])
    c.cookies.clear()
    r = c.post("/api/auth/verify-email", json={"token": tok_adm})
    check(r.status_code == 403 and r.json()["detail"]["code"] == "needs_session"
          and val("select is_email_verified from users where email = $1", adm) is False
          and val("select used_at from email_verification_tokens where token_hash = $1",
                  hashlib.sha256(tok_adm.encode()).hexdigest()) is None,
          "without a session: refused, nothing spent, not admin")
    login(c, rc)
    r = c.post("/api/auth/verify-email", json={"token": tok_adm})
    check(r.status_code == 403 and val("select is_email_verified from users where email = $1", adm) is False,
          "another account's session: refused")
    login(c, adm)
    check(c.get("/api/auth/me").json()["is_admin"] is False, "not admin before confirming")
    r = c.post("/api/auth/verify-email", json={"token": tok_adm})
    check(r.status_code == 200 and c.get("/api/auth/me").json()["is_admin"] is True,
          "its own session: confirmed, and admin from now on")

    print("\n── 7f. confirmations: per-business cap, refused sends give the slot back ──")
    key_r = val("select public_key from website_calculators where pro_id = $1", pro_r)
    ex("update website_calculators set mode = 'both' where pro_id = $1", pro_r)
    n_r = val("select count(*) from enquiry_confirmations where pro_id = $1", pro_r)
    cap = ec.MAX_PER_BUSINESS_DAY
    ec.MAX_PER_BUSINESS_DAY = n_r + 1
    try:
        OUTBOX.clear()
        r1 = pub_post(c, key_r, "contact", contact_body("Ida Erste", f"ida-{PID}@kunde.example"), site_r)
        r2 = pub_post(c, key_r, "contact", contact_body("Jan Zweiter", f"jan-{PID}@kunde.example"), site_r)
        check(len(mails_to(f"ida-{PID}@kunde.example")) == 1 and not mails_to(f"jan-{PID}@kunde.example"),
              "past the business's daily cap: no more confirmations")
        check(r1.status_code == 200 and r2.status_code == 200 and r2.json()["reference"],
              "the enquiry itself is taken either way")
    finally:
        ec.MAX_PER_BUSINESS_DAY = cap
    real = mailer.send_status

    async def refuse(**kw):
        return mailer.REFUSED
    mailer.send_status = refuse
    try:
        pub_post(c, key_r, "contact", contact_body("Kai Kurz", f"kai-{PID}@kunde.example"), site_r)
    finally:
        mailer.send_status = real
    h_kai = ec.recipient_hash(os.environ["JWT_SECRET"], f"kai-{PID}@kunde.example")
    check(val("select count(*) from enquiry_confirmations where recipient_hash = $1", h_kai) == 0,
          "a refused send does not use up the recipient's slot")
    OUTBOX.clear()
    pub_post(c, key_r, "contact", contact_body("Kai Kurz", f"kai-{PID}@kunde.example"), site_r)
    check(len(mails_to(f"kai-{PID}@kunde.example")) == 1, "the next one goes out")


with TestClient(entry.app) as c:
    print("\n── 1. e-mail confirmation ──")
    a = signup(c, "a")
    first = mails_to(a)
    check(len(first) == 1 and "bestätigen" in first[0]["subject"].lower(), "sign-up mails a confirmation link")
    tok1 = token_from(first[0]) if first else None
    check(bool(tok1) and first[0]["text"].count("https://app.stl.test/verify?token=") == 1,
          "the link points at /verify on the app")
    rows = c.portal.call(pg.fetch, "select * from email_verification_tokens where user_id = "
                         "(select id from users where email = $1)", a)
    check(len(rows) == 1 and rows[0]["token_hash"] == hashlib.sha256(tok1.encode()).hexdigest()
          and tok1 not in json.dumps([dict(r) for r in rows], default=str),
          "only the token's SHA-256 is stored, never the token")
    check(rows[0]["email"] == a and rows[0]["used_at"] is None, "bound to the address it was sent to")
    me = c.get("/api/auth/me").json()
    check(me["is_email_verified"] is False, "a new account starts unverified")

    # Resend limit: the sign-up mail plus two resends fill the hour.
    r1 = c.post("/api/auth/resend-verification")
    r2 = c.post("/api/auth/resend-verification")
    r3 = c.post("/api/auth/resend-verification")
    check(r1.status_code == 200 and r1.json()["sent"] and r2.status_code == 200,
          f"resend works ({r1.status_code} {r2.status_code})")
    check(r3.status_code == 429 and "Spam" in r3.json()["detail"], f"the fourth in an hour: 429 ({r3.status_code})")
    check(len(mails_to(a)) == 3, f"three mails in all ({len(mails_to(a))})")
    c.cookies.clear()
    check(c.post("/api/auth/resend-verification").status_code == 401, "resend needs a session")

    # Expiry.
    ex("update email_verification_tokens set expires_at = now() - interval '1 minute' "
       "where token_hash = $1", hashlib.sha256(tok1.encode()).hexdigest())
    r = c.post("/api/auth/verify-email", json={"token": tok1})
    check(r.status_code == 400 and "abgelaufen" in r.json()["detail"], "an expired link: 400")
    check(val("select is_email_verified from users where email = $1", a) is False, "and verifies nothing")
    # Single use, and the other open links are spent with it.
    tok2, tok3 = token_from(mails_to(a)[1]), token_from(mails_to(a)[2])
    r = c.post("/api/auth/verify-email", json={"token": tok2})
    check(r.status_code == 200 and r.json() == {"verified": True}, "a fresh link verifies (no session needed)")
    check(val("select is_email_verified from users where email = $1", a) is True, "the account is verified")
    r = c.post("/api/auth/verify-email", json={"token": tok2})
    check(r.status_code == 200 and r.json() == {"verified": True, "already": True},
          f"the same link again: 'already confirmed', not 'invalid' ({r.status_code} {r.text[:80]})")
    check(val("select count(*) from email_verification_tokens where token_hash = $1 and used_at is not null",
              hashlib.sha256(tok2.encode()).hexdigest()) == 1, "and it stays spent (single use)")
    r = c.post("/api/auth/verify-email", json={"token": tok3})
    check(r.status_code == 200 and r.json().get("already") is True
          and val("select used_at is not null from email_verification_tokens where token_hash = $1",
                  hashlib.sha256(tok3.encode()).hexdigest()) is True,
          "the other open link was spent with it (opened later: already confirmed)")
    check(c.post("/api/auth/verify-email", json={"token": "x" * 43}).status_code == 400, "an unknown token: 400")
    login(c, a)
    r = c.post("/api/auth/resend-verification")
    check(r.status_code == 200 and r.json()["already_verified"] is True, "a verified account is not asked again")

    # A link for an address the account no longer has verifies nothing.
    b = signup(c, "b")
    tok_b = token_from(mails_to(b)[0])
    ex("update users set email = $2 where email = $1", b, f"stl-b2-{PID}@stl-local.example.com")
    r = c.post("/api/auth/verify-email", json={"token": tok_b})
    check(r.status_code == 400, "a link for the old address does not verify the changed account")
    ex("update users set email = $1 where email = $2", b, f"stl-b2-{PID}@stl-local.example.com")
    check(val("select is_email_verified from users where email = $1", b) is False, "b is still unverified")

    # Admin: never asked.
    owner = signup(c, "owner-tmp")
    ex("update users set email = $2, is_email_verified = true where email = $1", owner, OWNER)
    login(c, OWNER)
    check(c.get("/api/auth/me").json()["is_admin"] is True, "the admin account (verified ADMIN_EMAILS address)")
    roleadm = signup(c, "roleadmin")
    ex("update users set role = 'admin' where email = $1", roleadm)
    login(c, roleadm)
    r = c.post("/api/auth/resend-verification")
    check(r.json().get("already_verified") is True, "a role=admin account is never asked to confirm")

    print("\n── 4. switching the widget on needs clearance ──")
    login(c, b)
    pro_b = pro_of(b)
    site_b = f"https://stl-b-{PID}.test"
    r = c.put("/api/calculator", json={"allowed_origins": [site_b], "privacy_url": f"{site_b}/ds"})
    check(r.status_code == 200 and r.json()["missing"] == [], "the widget itself is complete")
    r = c.put("/api/calculator", json={"enabled": True})
    check(r.status_code == 422 and r.json()["detail"]["code"] == "not_cleared"
          and r.json()["detail"]["missing"] == ["email_verified", "licence", "rates"],
          f"unverified, no licence, no rates: 422 ({r.text[:200]})")
    s = c.get("/api/calculator").json()
    check(s["enabled"] is False and s["clearance_missing"] == ["email_verified", "licence", "rates"]
          and s["clearance"]["licence_status"] == "missing" and s["clearance"]["rates_confirmed_at"] is None,
          "the settings page lists what is missing")
    check('data-api="https://app.stl.test"' in s["embed_snippet"], "the snippet carries data-api")
    r = c.post("/api/calculator/confirm-rates")
    check(r.status_code == 422 and r.json()["detail"]["code"] == "no_hourly_rate"
          and val("select rates_confirmed_at from pro_profiles where id = $1", pro_b) is None,
          f"no hourly rate: nothing to confirm yet ({r.status_code})")
    r = c.patch("/api/profile/pro", json={"hourly_rate": 58})
    check(r.status_code < 400, f"hourly rate saved ({r.status_code})")
    r = c.post("/api/calculator/confirm-rates")
    check(r.status_code == 200 and r.json()["clearance"]["rates_confirmed_at"]
          and r.json()["clearance_missing"] == ["email_verified", "licence"], "Preise bestätigt")
    r = c.put("/api/calculator", json={"enabled": True})
    check(r.status_code == 422 and r.json()["detail"]["message"] ==
          "Der Rechner kann erst eingeschaltet werden, wenn Ihre E-Mail-Adresse bestätigt und "
          "Ihr Gewerbeschein geprüft sind.", f"the message names what is missing ({r.text[:200]})")
    r = c.put("/api/calculator", json={"mode": "contact", "enabled": True})
    check(r.status_code == 422 and r.json()["detail"]["missing"] == ["email_verified"]
          and r.json()["detail"]["message"].startswith("Das Kontaktformular kann erst")
          and "Gewerbeschein" not in r.json()["detail"]["message"],
          "a contact form needs only the confirmed address, and says so")
    ex("update users set is_email_verified = true where email = $1", b)
    r = c.put("/api/calculator", json={"mode": "calculator", "enabled": True})
    check(r.status_code == 422 and r.json()["detail"]["missing"] == ["licence"],
          f"confirmed address and rates, licence pending: 422 ({r.text[:160]})")
    login(c, OWNER)
    r = c.patch(f"/api/admin/pros/{pro_b}/verify", json={"licence_status": "verified"})
    check(r.status_code == 200, "the admin verifies the licence")
    login(c, b)
    r = c.put("/api/calculator", json={"enabled": True})
    check(r.status_code == 200 and r.json()["enabled"] and r.json()["clearance_missing"] == []
          and r.json()["flagged"] is False, f"all clear: switched on ({r.status_code} {r.text[:160]})")

    # The licence is rejected later: the widget keeps running, the admin sees it.
    login(c, OWNER)
    c.patch(f"/api/admin/pros/{pro_b}/verify", json={"licence_status": "rejected"})
    login(c, b)
    s = c.get("/api/calculator").json()
    check(s["enabled"] is True and s["flagged"] is True and s["clearance_missing"] == ["licence"],
          "a running widget is not switched off; the page flags it")
    r = c.put("/api/calculator", json={"headline": "Was kostet Ihr Anstrich?"})
    check(r.status_code == 200, "and it can still be edited")
    r = c.put("/api/calculator", json={"enabled": False})
    r = c.put("/api/calculator", json={"enabled": True})
    check(r.status_code == 422 and r.json()["detail"]["missing"] == ["licence"],
          "switched off by the business, it cannot be switched on again without the licence")
    login(c, OWNER)
    c.patch(f"/api/admin/pros/{pro_b}/verify", json={"licence_status": "verified"})
    login(c, b)
    check(c.put("/api/calculator", json={"enabled": True}).status_code == 200, "licence back: on again")

    # A widget that was running before migration 100 (set directly, as the
    # migration leaves existing rows): grandfathered and flagged.
    g = signup(c, "grand")
    pro_g = pro_of(g)
    site_g = f"https://stl-g-{PID}.test"
    c.get("/api/calculator")
    ex("update website_calculators set enabled = true, mode = 'both', allowed_origins = $2, "
       "privacy_url = $3 where pro_id = $1", pro_g, [site_g], f"{site_g}/ds")
    ex("update pro_profiles set plan = 'team_plus', plan_status = 'active' where id = any($1::uuid[])",
       [pro_g, pro_b])
    r = c.put("/api/calculator", json={"headline": "Ihr Angebot"})
    check(r.status_code == 200 and r.json()["enabled"] and r.json()["flagged"],
          "a grandfathered widget keeps running and saving")

    print("\n── admin list of widgets running without clearance ──")
    login(c, b)
    check(c.get("/api/admin/widget-flags").status_code == 403, "a business cannot read the list")
    login(c, OWNER)
    r = c.get("/api/admin/widget-flags")
    flags = {f["pro_id"]: f for f in r.json()["flags"]}
    check(r.status_code == 200 and pro_g in flags
          and flags[pro_g]["missing"] == ["email_verified", "licence", "rates"] and flags[pro_g]["email"] == g,
          "the grandfathered widget is listed with what is missing")
    check(pro_b not in flags, "a cleared business is not listed")

    print("\n── 2. no personal data to an unconfirmed address ──")
    OUTBOX.clear()
    key_g = val("select public_key from website_calculators where pro_id = $1", pro_g)
    r = pub_post(c, key_g, "contact", contact_body("Berta Beispiel", f"berta-{PID}@kunde.example"), site_g)
    check(r.status_code == 200 and r.json()["reference"], f"an enquiry to the unverified business ({r.text[:120]})")
    to_g = mails_to(g)
    check(len(to_g) == 1, f"the business gets one mail ({len(to_g)})")
    if to_g:
        t = to_g[0]["subject"] + to_g[0]["text"]
        check("Berta" not in t and "berta@" not in t and "1100" not in to_g[0]["subject"],
              "without the enquirer's name, address or postcode")
        check("in der App" in t and "Bestätigen Sie Ihre E-Mail-Adresse" in t, "it says where to look and why")
    note = q1("select n.title, n.body from notifications n join users u on u.id = n.user_id "
              "where u.email = $1 and n.kind = 'web_inquiry' order by n.created_at desc limit 1", g)
    check(note is not None and "Berta Beispiel" in note["body"], "the in-app notice has the details")
    ex("update users set is_email_verified = true where email = $1", g)
    # Visitors see only the saved "Kontakt für Besucher"; here it is the login address.
    ex("update website_calculators set contact_email = $2 where pro_id = $1", pro_g, g)
    OUTBOX.clear()
    pub_post(c, key_g, "contact", contact_body("Carl Conrad", f"carl-{PID}@kunde.example"), site_g)
    to_g = mails_to(g)
    check(len(to_g) == 1 and "Carl Conrad" in to_g[0]["text"], "once confirmed, the mail carries the details")

    print("\n── 3. the enquirer's confirmation ──")
    key_b = val("select public_key from website_calculators where pro_id = $1", pro_b)
    conf = mails_to(f"carl-{PID}@kunde.example")
    check(len(conf) == 1 and conf[0]["subject"] == f"Ihre Anfrage bei Betrieb grand {PID}",
          "the visitor gets a confirmation")
    if conf:
        t = conf[0]["text"]
        check("Bitte um Rückruf" not in t and "Kontaktformular" in t and "meldet sich bei Ihnen" in t
              and re.search(r"A-[A-Z0-9]{6}", t), "reference and next step, never the message repeated")
        check(conf[0]["reply_to"] == g,
              "Reply-To: the visitor contact address, which is the business's confirmed address")
    # A separate public address: the login address is never shown to a visitor.
    ex("update website_calculators set contact_email = $2 where pro_id = $1", pro_g, f"buero-{PID}@stl-g.test")
    OUTBOX.clear()
    pub_post(c, key_g, "contact", contact_body("Clara Conrad", f"clara-{PID}@kunde.example"), site_g)
    conf = mails_to(f"clara-{PID}@kunde.example")
    check(len(conf) == 1 and conf[0]["reply_to"] is None and g not in conf[0]["text"]
          and f"buero-{PID}@stl-g.test" in conf[0]["text"],
          "public address differs from the login: no Reply-To, the login address appears nowhere")
    # Attacker-chosen text: the name is not echoed, a phishing business name is not used.
    OUTBOX.clear()
    phish = "Konto gesperrt! Jetzt entsperren: sicher-login.example/x"
    pub_post(c, key_g, "contact", contact_body(phish, f"opfer-{PID}@kunde.example"), site_g)
    conf = mails_to(f"opfer-{PID}@kunde.example")
    check(len(conf) == 1 and conf[0]["text"].startswith("Guten Tag,\n") and "sicher-login" not in conf[0]["text"],
          "a name that is not a name is not echoed")
    old_name = val("select business_name from pro_profiles where id = $1", pro_g)
    ex("update pro_profiles set business_name = $2 where id = $1", pro_g,
       "PayPal Sicherheit: Konto bestaetigen unter pp-sicher.example")
    OUTBOX.clear()
    pub_post(c, key_g, "contact", contact_body("Olga Opfer", f"olga-{PID}@kunde.example"), site_g)
    conf = mails_to(f"olga-{PID}@kunde.example")
    check(len(conf) == 1 and conf[0]["subject"] == "Ihre Anfrage ist angekommen"
          and "pp-sicher" not in conf[0]["text"], "a business name with a domain: neutral subject and body")
    ex("update pro_profiles set business_name = $2 where id = $1", pro_g, old_name)
    # Calculator enquiry with the shown range.
    answers = {"wandflaeche": 80, "untergrund": "raufaser", "auftraggeber": "mieter"}
    est = pub_post(c, key_b, "estimate", {"job_key": "maler.innenanstrich", "answers": answers,
                                          "website": ""}, site_b).json()
    OUTBOX.clear()
    r = pub_post(c, key_b, "inquiry", {"submission_id": str(uuid.uuid4()), "job_key": "maler.innenanstrich",
                                       "answers": answers, "estimate_ref": est.get("estimate_ref"),
                                       "name": "Dora Danzer", "email": f"dora-{PID}@kunde.example",
                                       "message": "Bitte im März.", "consent": True, "website": ""}, site_b)
    conf = mails_to(f"dora-{PID}@kunde.example")
    check(r.status_code == 200 and len(conf) == 1, f"calculator enquiry: confirmed ({r.status_code})")
    check(bool(conf) and conf[0]["reply_to"] is None, "no visitor contact address saved: no Reply-To")
    if conf and est.get("low_gross"):
        lo = f"{est['low_gross']:,}".replace(",", ".")
        check(lo in conf[0]["text"] and "Unverbindliche" in conf[0]["text"]
              and "Innenanstrich" in conf[0]["text"] and "Bitte im März" not in conf[0]["text"],
              "with the job, the range the visitor saw, the 'unverbindlich' note")
    OUTBOX.clear()
    pub_post(c, key_b, "inquiry", {"submission_id": str(uuid.uuid4()), "job_key": "maler.innenanstrich",
                                   "answers": answers, "name": "Emil Ernst", "email": f"emil-{PID}@kunde.example",
                                   "consent": True, "website": ""}, site_b)
    conf = mails_to(f"emil-{PID}@kunde.example")
    check(len(conf) == 1 and "Schätzung" not in conf[0]["text"] and "€" not in conf[0]["text"],
          "no range shown (no estimate_ref): no price in the mail")
    # Spam and honeypot.
    OUTBOX.clear()
    r = pub_post(c, key_g, "contact", contact_body("Spam Bot", f"spam-{PID}@kunde.example",
                                                   "Great offer https://spam.example/x"), site_g)
    check(r.status_code == 200 and not mails_to(f"spam-{PID}@kunde.example"), "a message with a link: no confirmation")
    r = pub_post(c, key_g, "contact", {**contact_body("Hon Ey", f"honey-{PID}@kunde.example"), "website": "x"}, site_g)
    check(r.status_code == 200 and r.json()["reference"] is None and not mails_to(f"honey-{PID}@kunde.example"),
          "the honeypot: nothing stored, nothing sent")
    # Held: business h on an ended trial.
    h = signup(c, "held")
    pro_h = pro_of(h)
    ex("update users set is_email_verified = true where email = $1", h)
    site_h = f"https://stl-h-{PID}.test"
    c.get("/api/calculator")
    r = c.put("/api/calculator", json={"mode": "contact", "allowed_origins": [site_h],
                                       "privacy_url": f"{site_h}/ds", "enabled": True})
    check(r.status_code == 200, "a contact form needs no licence or rates")
    ex("update pro_profiles set trial_ends_at = now() - interval '1 day' where id = $1", pro_h)
    OUTBOX.clear()
    key_h = val("select public_key from website_calculators where pro_id = $1", pro_h)
    r = pub_post(c, key_h, "contact", contact_body("Frieda Fuchs", f"frieda-{PID}@kunde.example"), site_h)
    held = val("select count(*) from held_enquiries where pro_id = $1", pro_h)
    check(r.status_code == 200 and r.json()["reference"] and held == 1, "the enquiry is held (trial ended)")
    check(not mails_to(f"frieda-{PID}@kunde.example"), "a held enquiry gets no confirmation")
    # Per recipient: 3 a day, across businesses.
    OUTBOX.clear()
    for key, site in [(key_g, site_g), (key_b, None), (key_g, site_g), (key_g, site_g)]:
        if site is None:
            pub_post(c, key_b, "inquiry", {"submission_id": str(uuid.uuid4()), "job_key": "maler.innenanstrich",
                                           "answers": answers, "name": "Gerd Gans", "email": f"gerd-{PID}@kunde.example",
                                           "consent": True, "website": ""}, site_b)
        else:
            pub_post(c, key, "contact", contact_body("Gerd Gans", f"gerd-{PID}@kunde.example"), site)
    check(len(mails_to(f"gerd-{PID}@kunde.example")) == 3, f"four enquiries, three confirmations ({len(mails_to(f'gerd-{PID}@kunde.example'))})")
    pub_post(c, key_g, "contact", contact_body("Gerd Gans", f"Gerd-{PID}+neu@kunde.example"), site_g)
    check(not mails_to(f"Gerd-{PID}+neu@kunde.example") and not mails_to(f"gerd-{PID}+neu@kunde.example"),
          "a +tag is the same mailbox: still limited")
    from services import enquirer_confirmation as ec  # noqa: E402
    gerd_hash = ec.recipient_hash(os.environ["JWT_SECRET"], f"gerd-{PID}@kunde.example")
    stored = c.portal.call(pg.fetch, "select pro_id::text as pro_id, recipient_hash from enquiry_confirmations "
                           "where recipient_hash = $1", gerd_hash)
    columns = val("select string_agg(column_name, ',') from information_schema.columns "
                  "where table_name = 'enquiry_confirmations'")
    check(len(stored) == 3 and {r["pro_id"] for r in stored} == {pro_g, pro_b}
          and set(columns.split(",")) == {"id", "pro_id", "recipient_hash", "created_at"},
          "the counter keeps a salted hash per business, never the address")

    print("\n── 5. cross-tenant ──")
    login(c, a)
    pro_a = pro_of(a)
    s = c.get("/api/calculator").json()
    check(s["clearance"]["rates_confirmed_at"] is None and s["clearance"]["licence_status"] == "missing",
          "a's clearance is a's own (b's confirmation and licence do not show)")
    rb = val("select rates_confirmed_at from pro_profiles where id = $1", pro_b)
    ex("update pro_profiles set hourly_rate = 61 where id = $1", pro_a)
    c.post("/api/calculator/confirm-rates")
    check(val("select rates_confirmed_at from pro_profiles where id = $1", pro_b) == rb
          and val("select rates_confirmed_at from pro_profiles where id = $1", pro_a) is not None,
          "a's confirm-rates touches a's profile only")
    n_before = val("select count(*) from email_verification_tokens where user_id = "
                   "(select id from users where email = $1)", g)
    login(c, h)
    c.post("/api/auth/resend-verification")
    check(val("select count(*) from email_verification_tokens where user_id = "
              "(select id from users where email = $1)", g) == n_before,
          "a resend creates tokens for the caller only")
    c2 = signup(c, "c2")
    tok_c2 = token_from(mails_to(c2)[0])
    login(c, h)
    c.post("/api/auth/verify-email", json={"token": tok_c2})
    check(val("select is_email_verified from users where email = $1", c2) is True
          and val("select count(*) from email_verification_tokens t join users u on u.id = t.user_id "
                  "where u.email = $1 and t.used_at is not null", h) == 0,
          "a token verifies the account it was issued for, whoever's session opens it")
    login(c, OWNER)
    flags = {f["pro_id"] for f in c.get("/api/admin/widget-flags").json()["flags"]}
    check(pro_a not in flags and pro_h not in flags, "the admin list holds only enabled, flagged widgets")

    print("\n── 6. purge ──")
    ex("update email_verification_tokens set created_at = now() - interval '30 days', "
       "expires_at = now() - interval '28 days', used_at = now() - interval '29 days' where user_id = (select id from users where email = $1)", b)
    ex("update enquiry_confirmations set created_at = now() - interval '3 days' where pro_id = $1", pro_g)
    from services import email_verification, enquirer_confirmation  # noqa: E402
    n_tok = c.portal.call(email_verification.purge)
    n_conf = c.portal.call(enquirer_confirmation.purge, 2)
    check(n_tok >= 1 and val("select count(*) from email_verification_tokens where user_id = "
                             "(select id from users where email = $1)", b) == 0, f"old tokens purged ({n_tok})")
    check(n_conf >= 1 and val("select count(*) from enquiry_confirmations where pro_id = $1", pro_g) == 0,
          f"old counter rows purged ({n_conf})")
    check(val("select count(*) from enquiry_confirmations where pro_id = $1", pro_b) >= 1,
          "another business's recent rows stay")

    review_fixes(c)

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
