"""Sign-up limit per caller address and the admin's repeat-trial hint (Wave 1 follow-ups).

Runs against a scratch database with migrations through 098:
    DATABASE_URL=postgresql://... python backend/tests/test_signup_limit_db.py

1. /auth/register allows REGISTER_MAX_PER_IP (default 5) attempts per address
   in a sliding hour; the next answers 429. Another address is not affected,
   refused attempts count too, and REGISTER_MAX_PER_IP=0 switches it off.
2. GET /api/admin/plans names an earlier business with the same phone, UID,
   or name and postcode as `repeat_of`; unrelated businesses have none.
3. The plan catalogue leaves out Team entries marked "geplant".
"""
from __future__ import annotations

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
OWNER = f"limit-owner-{PID}@limit-local.example.com"
os.environ.setdefault("JWT_SECRET", "limit-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ["ADMIN_EMAILS"] = OWNER
os.environ.pop("REGISTER_MAX_PER_IP", None)
os.environ.pop("VERCEL", None)
os.environ.pop("TURNSTILE_SITE_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import plan_catalog  # noqa: E402

PW = "Sichergenug!23"
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def reg(c, email, ip=None):
    c.cookies.clear()
    headers = {"X-Forwarded-For": ip} if ip else {}
    return c.post("/api/auth/register", headers=headers, json={
        "email": email, "password": PW, "name": "Inhaber Test",
        "accepted_terms": True, "accepted_privacy": True})


def onboard(c, email, company, phone=None, postal="1100", vat=None):
    c.cookies.clear()
    c.post("/api/auth/login", json={"email": email, "password": PW})
    body = {"country": "AT", "address": "Werkgasse 4", "postal_code": postal, "city": "Wien",
            "contact_person": "Inhaber Test", "company_name": company, "lang": "de",
            "trades": ["painting"]}
    if phone:
        body["phone"] = phone
    r = c.post("/api/auth/onboarding", json=body)
    assert r.status_code < 400, r.text[:200]
    if vat:
        c.portal.call(pg.execute, "update pro_profiles p set vat_id = $2 from users u "
                      "where u.id = p.user_id and u.email = $1", email, vat)
    c.portal.call(pg.execute, "update pro_profiles p set created_at = clock_timestamp() from users u "
                  "where u.id = p.user_id and u.email = $1", email)


with TestClient(entry.app) as c:
    print("\n── sign-up limit per address ──")
    ip_a, ip_b = f"203.0.113.{PID % 200 + 1}", f"198.51.100.{PID % 200 + 1}"
    codes = [reg(c, f"lim-a{i}-{PID}@limit-local.example.com", ip_a).status_code for i in range(5)]
    check(codes == [201] * 5, f"five sign-ups from one address pass ({codes})")
    r = reg(c, f"lim-a5-{PID}@limit-local.example.com", ip_a)
    check(r.status_code == 429 and "zu viele Konten" in r.json().get("detail", ""),
          f"the sixth from the same address: 429 ({r.status_code})")
    n = c.portal.call(pg.fetchval, "select count(*) from users where email = $1",
                      f"lim-a5-{PID}@limit-local.example.com")
    check(n == 0, "no account was created by the refused attempt")
    r = reg(c, f"lim-b0-{PID}@limit-local.example.com", ip_b)
    check(r.status_code == 201, "another address is not affected")
    r = reg(c, f"lim-a0-{PID}@limit-local.example.com", ip_b)
    check(r.status_code == 400, "a refused attempt (address taken) answers as before")
    for i in range(3):
        reg(c, f"lim-a0-{PID}@limit-local.example.com", ip_b)
    r = reg(c, f"lim-b9-{PID}@limit-local.example.com", ip_b)
    check(r.status_code == 429, "refused attempts count toward the limit too")
    c.portal.call(pg.execute, "update platform_settings set value = jsonb_set(value, '{last}', "
                  "to_jsonb((now() - interval '61 minutes')::text)) where key = $1",
                  f"login_attempt:register:{ip_a}")
    r = reg(c, f"lim-a6-{PID}@limit-local.example.com", ip_a)
    check(r.status_code == 201, "after a quiet hour the address can sign up again")
    os.environ["REGISTER_MAX_PER_IP"] = "0"
    codes = {reg(c, f"lim-off{i}-{PID}@limit-local.example.com", ip_b).status_code for i in range(3)}
    check(codes == {201}, f"REGISTER_MAX_PER_IP=0 switches the limit off ({codes})")
    os.environ.pop("REGISTER_MAX_PER_IP", None)
    r = reg(c, f"lim-noip-{PID}@limit-local.example.com")
    check(r.status_code == 201, "without a usable address (local run) nothing is counted")
    os.environ["VERCEL"] = "1"
    try:
        key = "login_attempt:register:unknown"
        c.portal.call(pg.execute, "delete from platform_settings where key = $1", key)
        reg(c, f"lim-vc-{PID}@limit-local.example.com")
        cnt = c.portal.call(pg.fetchval, "select (value->>'count')::int from platform_settings where key = $1", key)
        check(cnt == 1, "on Vercel a caller without a usable address is counted as 'unknown'")
        c.portal.call(pg.execute, "delete from platform_settings where key = $1", key)
    finally:
        os.environ.pop("VERCEL", None)
    swept = c.portal.call(pg.fetchval, "select count(*) from platform_settings where key like 'login_attempt:register:%'")
    check(swept >= 2, "the counters live under login_attempt: (removed by the daily sweep)")

    print("\n── repeat-trial hint for the admin ──")
    os.environ["REGISTER_MAX_PER_IP"] = "0"
    mails = {t: f"rep-{t}-{PID}@limit-local.example.com" for t in
             ("first", "phone", "vat", "name", "other", "vat0")}
    for m in [OWNER, *mails.values()]:
        assert reg(c, m).status_code == 201
    c.portal.call(pg.execute, "update users set is_email_verified = true where email = $1", OWNER)
    onboard(c, mails["first"], f"Malerei Erst {PID}", phone="+43 664 123 45 67", vat=f"ATU{PID % 10**8:08d}")
    onboard(c, mails["phone"], f"Ganz Anders {PID}", phone="0043664 1234567", postal="4020")
    onboard(c, mails["vat"], f"Noch Anders {PID}", postal="5020", vat=f"atu {PID % 10**8:08d}")
    onboard(c, mails["name"], f"  malerei erst {PID} ", postal="1100")
    onboard(c, mails["other"], f"Fremder Betrieb {PID}", phone="+43 1 999 88 77", postal="8010")
    onboard(c, mails["vat0"], f"Ohne Nummer {PID}", postal="6020")
    c.cookies.clear()
    c.post("/api/auth/login", json={"email": OWNER, "password": PW})
    rows = c.get("/api/admin/plans", params={"q": str(PID), "limit": 500}).json()["businesses"]
    by = {r["email"]: r for r in rows}
    first = f"Malerei Erst {PID}"
    check(by[mails["first"]]["repeat_of"] is None, "the first business has no hint")
    check(by[mails["phone"]]["repeat_of"] == first, "same phone (other spelling): hint names the first")
    check(by[mails["vat"]]["repeat_of"] == first, "same UID (case, spaces): hint names the first")
    check(by[mails["name"]]["repeat_of"] == first, "same name and postcode: hint names the first")
    check(by[mails["other"]]["repeat_of"] is None, "an unrelated business has no hint")
    check(by[mails["vat0"]]["repeat_of"] is None, "a business without phone or UID is not matched on blanks")
    os.environ.pop("REGISTER_MAX_PER_IP", None)

    print("\n── Team plan shows only what exists ──")
    items = c.portal.call(plan_catalog.items)
    team = next((i for i in items if i["key"] == "team"), None)
    text = json.dumps(team, ensure_ascii=False) if team else ""
    check(team is not None and "Projekte" in text, "Team is on the plan page with Projekte")
    check("Mitarbeiter anlegen" not in text and "Logins mit Rollen" not in text,
          "the staff and login promises marked 'geplant' are left out")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
