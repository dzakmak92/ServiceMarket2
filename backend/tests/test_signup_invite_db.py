"""Invite-only sign-up, the tax-status step and the invoice checklist,
through the real routes and a real database (migration 097).

  B10  with REGISTRATION_MODE=invite /auth/register needs a valid, unused,
       unexpired invite token; the token is checked before the user row is
       written, is spent by the sign-up, and links the prospect.
  P5   open is the default: a valid token still links the prospect; an
       invalid, used or expired one does not stop the sign-up, the account
       is opened without the link and the answer says so (invite_status).
  B11  onboarding records the Kleinunternehmer answer with its time
       (pro_profiles.tax_status_confirmed_at); Settings confirms it too.
  3B   GET /api/profile/pro/readiness lists what is missing before the
       business can write invoices, per business (cross-tenant check).

Needs a scratch database with migrations through 097:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_signup_invite_db.py
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "signup-invite-local-only-not-a-secret")
# This file switches the mode itself; start from the production default.
os.environ.pop("REGISTRATION_MODE", None)
PID = os.getpid()
BOSS = f"boss-{PID}@signup-local.example.com"
# Read when auth.py is imported: an admin address, which gets no bypass.
os.environ["ADMIN_EMAILS"] = BOSS
os.environ["FRONTEND_URL"] = "https://app.signup.test"

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import prospect_sales  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


PW = "Sichergenug!23"
IBAN = "AT611904300234573201"


def q1(sql, *a):
    return c.portal.call(pg.fetchrow, sql, *a)


def ex(sql, *a):
    return c.portal.call(pg.execute, sql, *a)


def mode(m):
    if m is None:
        os.environ.pop("REGISTRATION_MODE", None)
    else:
        os.environ["REGISTRATION_MODE"] = m


def prospect(tag, *, days=60, dnc=False):
    """A prospect with a fresh invite token, the way make_invite stores it."""
    token = prospect_sales.new_token()
    row = q1("insert into prospects (source, name, category_key, email, invite_hash, invite_expires_at, "
             "do_not_contact) values ('manual', $1, 'maler', $2, $3, now() + make_interval(days => $4), $5) "
             "returning id::text as id",
             f"Betrieb {tag} {PID}", f"office-{tag}-{PID}@signup-local.example.com",
             prospect_sales.token_hash(token), days, dnc)
    return row["id"], token


def register(email, invite=None):
    c.cookies.clear()
    body = {"email": email, "password": PW, "name": "Inhaberin Test",
            "accepted_terms": True, "accepted_privacy": True}
    if invite is not None:
        body["invite"] = invite
    return c.post("/api/auth/register", json=body)


def users_with(email):
    return q1("select count(*) as n from users where email = $1", email)["n"]


def login(email):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200, r.text[:200]
    return r


def onboard(email, **extra):
    login(email)
    body = {"country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
            "contact_person": "Inhaberin Test", "company_name": f"Firma {email[:6]}", "lang": "de",
            "trades": ["painting"], **extra}
    return c.post("/api/auth/onboarding", json=body)


def missing_keys(r):
    return [m["key"] for m in r.json()["missing"]]


with TestClient(entry.app) as c:
    print("── the mode ──")
    mode(None)
    r = c.get("/api/auth/registration")
    check(r.status_code == 200 and r.json() == {"mode": "open"}, f"unset means open (P5) ({r.text[:80]})")
    mode("Open")
    check(c.get("/api/auth/registration").json()["mode"] == "open", "REGISTRATION_MODE=open opens it")
    mode("invite")
    check(c.get("/api/auth/registration").json()["mode"] == "invite", "REGISTRATION_MODE=invite closes it")
    mode("opne")
    check(c.get("/api/auth/registration").json()["mode"] == "invite", "a typo is invite, not open")

    print("\n── invite only (B10, REGISTRATION_MODE=invite) ──")
    mode("invite")
    e1 = f"no-token-{PID}@signup-local.example.com"
    r = register(e1)
    check(r.status_code == 403, f"no token: 403 ({r.status_code})")
    check(users_with(e1) == 0, "and no user row was written")
    r = register(e1, invite="")
    check(r.status_code == 403, "an empty token: 403")
    r = register(e1, invite="not-a-real-token")
    check(r.status_code == 403 and users_with(e1) == 0, f"a wrong token: 403, no user ({r.status_code})")

    _pid_old, tok_old = prospect("expired", days=-1)
    r = register(e1, invite=tok_old)
    check(r.status_code == 403 and users_with(e1) == 0, "an expired token: 403, no user")
    _pid_dnc, tok_dnc = prospect("objector", dnc=True)
    r = register(e1, invite=tok_dnc)
    check(r.status_code == 403 and users_with(e1) == 0, "a token of an objector: 403, no user")

    # Refused without an invite even when the address exists: the answer
    # does not say whether an account is there.
    pid_a, tok_a = prospect("a")
    pid_b, tok_b = prospect("b")
    ea = f"invited-a-{PID}@signup-local.example.com"
    r = register(ea, invite=tok_a)
    check(r.status_code == 201, f"a valid token: 201 ({r.status_code} {r.text[:120]})")
    user_a = r.json()
    p = q1("select user_id::text as user_id, status, invite_hash, invite_expires_at from prospects where id = $1",
           pid_a)
    check(p["user_id"] == user_a["id"], "the prospect is linked to the new account")
    check(p["status"] == "customer", f"and became a customer (migration 102) ({p['status']})")
    check(p["invite_hash"] is None and p["invite_expires_at"] is None, "and the token is spent")
    act = q1("select count(*) as n from prospect_activities where prospect_id = $1 and outcome = 'account_linked'",
             pid_a)
    check(act["n"] == 1, "the link is in the prospect's activity log")
    check(q1("select user_id from prospects where id = $1", pid_b)["user_id"] is None,
          "another prospect's invite is untouched (cross-tenant)")

    r = register(f"second-{PID}@signup-local.example.com", invite=tok_a)
    check(r.status_code == 403, f"the same token again: 403 ({r.status_code})")
    check(users_with(f"second-{PID}@signup-local.example.com") == 0, "and no second account")
    r = register(ea, invite=tok_b)
    check(r.status_code == 400, f"a taken address with a valid token: 400 as before ({r.status_code})")
    check(q1("select user_id from prospects where id = $1", pid_b)["user_id"] is None,
          "and the unused invite stays unused")
    check(c.get(f"/api/prospector-open/invite/{tok_a}").status_code == 404,
          "the public invite lookup says it is spent")

    print("\n── what keeps working in invite mode ──")
    r = login(ea)
    check(r.json()["email"] == ea, "the invited account signs in")
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": ea, "password": "falsch-falsch"})
    check(r.status_code == 401, "a wrong password is still 401")
    r = c.post("/api/auth/forgot-password", json={"email": ea})
    check(r.status_code == 200 and r.json()["sent"] is True, "password reset still answers")
    # No exemption for admin addresses: they are known, and one without an
    # account yet would otherwise be open to anyone (review finding).
    r = register(BOSS)
    check(r.status_code == 403, f"an admin address needs an invite too ({r.status_code})")
    check(users_with(BOSS) == 0, "and no account is written for it")
    _, tok_boss = prospect("boss")
    r = register(BOSS, invite=tok_boss)
    check(r.status_code == 201, f"with an invite it signs up ({r.status_code})")
    check(r.json().get("role") == "tradesperson", "as a plain account")
    me = c.get("/api/auth/me").json()
    check(me.get("is_admin") is False, "admin rights still wait for the e-mail verification")

    print("\n── open mode (the default, P5) ──")
    mode(None)
    eo = f"open-{PID}@signup-local.example.com"
    r = register(eo)
    check(r.status_code == 201, f"no token needed ({r.status_code})")
    check("invite_status" not in r.json(), "no invite sent: nothing said about one")
    pid_c, tok_c = prospect("c")
    ec = f"open-invited-{PID}@signup-local.example.com"
    r = register(ec, invite=tok_c)
    check(r.status_code == 201 and q1("select user_id::text as u from prospects where id = $1", pid_c)["u"]
          == r.json()["id"], "a token still links the prospect")
    check(r.json().get("invite_status") == "linked", f"and the answer says linked ({r.json().get('invite_status')})")
    pc = q1("select status, invite_hash from prospects where id = $1", pid_c)
    check(pc["status"] == "customer" and pc["invite_hash"] is None,
          "became a customer and the token is spent, as in invite mode")
    eb = f"open-bad-{PID}@signup-local.example.com"
    r = register(eb, invite="not-a-real-token")
    check(r.status_code == 201, "a bad token does not stop an open sign-up")
    check(r.json().get("invite_status") == "invalid", "and the answer says the invite was not used")
    check(users_with(eb) == 1, "the account exists")
    # A used token (tok_c, spent above), an expired one and an objector's.
    r = register(f"open-used-{PID}@signup-local.example.com", invite=tok_c)
    check(r.status_code == 201 and r.json().get("invite_status") == "invalid", "a used token: signed up, not linked")
    check(q1("select user_id::text as u from prospects where id = $1", pid_c)["u"] != r.json()["id"],
          "the prospect keeps its first account")
    pid_x, tok_x = prospect("expired-open", days=-1)
    r = register(f"open-expired-{PID}@signup-local.example.com", invite=tok_x)
    check(r.status_code == 201 and r.json().get("invite_status") == "invalid", "an expired token: signed up, not linked")
    check(q1("select user_id from prospects where id = $1", pid_x)["user_id"] is None, "the expired prospect stays unlinked")
    pid_o, tok_o = prospect("objector-open", dnc=True)
    r = register(f"open-objector-{PID}@signup-local.example.com", invite=tok_o)
    check(r.status_code == 201 and r.json().get("invite_status") == "invalid", "an objector's token: signed up, not linked")
    check(q1("select user_id from prospects where id = $1", pid_o)["user_id"] is None, "the objector stays unlinked")
    mode("invite")
    r = register(f"invite-again-{PID}@signup-local.example.com")
    check(r.status_code == 403, "switched back to invite: no token is 403 again")
    mode(None)

    print("\n── the tax-status step (B11) ──")
    r = onboard(ea, is_kleinunternehmer=True, tax_number=" 12 345/6789 ", bank_iban="AT61 1904 3002 3457 3201")
    check(r.status_code == 200, f"onboarding with the tax answer ({r.status_code} {r.text[:120]})")
    pa = c.get("/api/profile/pro").json()
    check(pa["is_kleinunternehmer"] is True, "Kleinunternehmer is stored")
    check(pa["tax_status_confirmed_at"] is not None, "and when it was answered")
    check(pa["tax_number"] == "12 345/6789" and pa["bank_iban"] == IBAN,
          f"Steuernummer and IBAN are stored, the IBAN without spaces ({pa['bank_iban']})")

    r = onboard(eo, bank_iban="AT00 1234")
    check(r.status_code == 422, f"a wrong IBAN is refused ({r.status_code})")
    check(c.get("/api/auth/me").json().get("onboarding_complete") is False, "and onboarding is not done")
    r = onboard(eo, vat_id="atu 1234.5678")
    check(r.status_code == 200, "onboarding without the tax answer still finishes (older client)")
    po = c.get("/api/profile/pro").json()
    check(po["tax_status_confirmed_at"] is None and po["is_kleinunternehmer"] is False,
          "unanswered stays unconfirmed")
    check(po["vat_id"] == "ATU12345678", f"the UID is stored the way it is printed ({po['vat_id']})")

    print("\n── ready to invoice (3B) ──")
    login(eo)
    r = c.get("/api/profile/pro/readiness")
    check(r.status_code == 200, f"the checklist answers ({r.status_code})")
    keys = missing_keys(r)
    check(keys == ["tax_status", "iban", "licence", "logo"], f"missing for the open-mode pro: {keys}")
    check(r.json()["ready"] is False, "not ready")
    check(all(m["to"].startswith("/settings?tab=") for m in r.json()["missing"]), "each item links to Settings")
    logo = [m for m in r.json()["missing"] if m["key"] == "logo"][0]
    check(logo["optional"] is True, "the logo is optional")

    # Settings: confirming the answer as it is.
    r = c.patch("/api/profile/pro", json={"tax_status_confirmed": True})
    check(r.status_code == 200 and r.json()["tax_status_confirmed_at"] is not None,
          "Settings confirms the tax status without changing it")
    check(r.json()["is_kleinunternehmer"] is False, "and leaves the answer as it was")
    check("tax_status" not in missing_keys(c.get("/api/profile/pro/readiness")), "so it leaves the list")

    # Cross-tenant: the other business's answer and list are its own.
    login(ea)
    ra = c.get("/api/profile/pro/readiness").json()
    check([m["key"] for m in ra["missing"]] == ["licence", "logo"],
          f"the invited pro's own list ({[m['key'] for m in ra['missing']]})")
    t_a = q1("select tax_status_confirmed_at as t from pro_profiles where user_id = $1::uuid", user_a["id"])["t"]
    login(eo)
    c.patch("/api/profile/pro", json={"is_kleinunternehmer": True})
    t_a2 = q1("select tax_status_confirmed_at as t from pro_profiles where user_id = $1::uuid", user_a["id"])["t"]
    check(t_a == t_a2, "one business confirming does not touch the other's timestamp")

    # An Austrian non-Kleinunternehmer needs the UID; a Kleinunternehmer the Steuernummer will do.
    ex("update pro_profiles set is_kleinunternehmer = false, vat_id = null, tax_number = '1' "
       "where user_id = (select id from users where email = $1)", eo)
    check("tax_id" in missing_keys(c.get("/api/profile/pro/readiness")),
          "AT without Kleinunternehmer: the Steuernummer alone is not enough")
    c.patch("/api/profile/pro", json={"is_kleinunternehmer": True})
    check("tax_id" not in missing_keys(c.get("/api/profile/pro/readiness")),
          "as Kleinunternehmer it is")
    ex("update pro_profiles set business_postal_code = '' where user_id = (select id from users where email = $1)", eo)
    check("address" in missing_keys(c.get("/api/profile/pro/readiness")), "an incomplete address is listed")

    login(ea)
    ex("update pro_profiles set licence_status = 'verified' where user_id = $1::uuid", user_a["id"])
    ra = c.get("/api/profile/pro/readiness").json()
    check(ra["ready"] is True and [m["key"] for m in ra["missing"]] == ["logo"],
          "verified Gewerbeschein: ready, only the optional logo left")

    c.cookies.clear()
    check(c.get("/api/profile/pro/readiness").status_code == 401, "signed out: 401")

print("\nALL PASS" if not fails else f"\n{len(fails)} FAILED: " + "; ".join(fails))
sys.exit(1 if fails else 0)
