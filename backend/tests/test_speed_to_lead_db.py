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
os.environ["ADMIN_EMAILS"] = OWNER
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
    check(c.post("/api/auth/verify-email", json={"token": tok2}).status_code == 400, "the same link again: 400")
    check(c.post("/api/auth/verify-email", json={"token": tok3}).status_code == 400,
          "the other open link was spent with it")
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
    check(r.status_code == 200 and r.json()["clearance"]["rates_confirmed_at"]
          and r.json()["clearance_missing"] == ["email_verified", "licence"], "Preise bestätigt")
    r = c.put("/api/calculator", json={"mode": "contact", "enabled": True})
    check(r.status_code == 422 and r.json()["detail"]["missing"] == ["email_verified"],
          "a contact form needs only the confirmed address")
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
        check(conf[0]["reply_to"] == g, "Reply-To is the business's confirmed address")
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

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
