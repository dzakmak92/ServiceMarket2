"""Contact-only enquiry (migration 095, plan item B8) through the real routes
and a real database.

Two Betriebe: a Folierer whose trade has no calculator (so before 095 it got
no web enquiries at all) switches its widget to the plain contact form, and
a Maler runs the calculator and the form side by side ("both"). Checks the
settings, the public /contact route with all its refusals, the lead each
enquiry becomes (no Leistung, no estimate, "Kontaktformular" in the inbox),
idempotent resubmits, the shared rate limit, and that neither Betrieb ever
sees or reaches the other's enquiries. Needs a scratch database with
migrations through 095:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_contact_enquiry_db.py
"""
from __future__ import annotations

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

os.environ.setdefault("JWT_SECRET", "kontakt-local-only-not-a-secret")
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ["FRONTEND_URL"] = "https://app.kontakt.test"

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from repositories import calculators as calc_repo  # noqa: E402
from services import calculator_public as cp  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


PID = os.getpid()
PW = "Sichergenug!23"
SITE_F = "folie-a.test"
SITE_M = "maler-b.test"
ORIGIN_F = f"https://{SITE_F}"
ORIGIN_M = f"https://{SITE_M}"


def signup(c, tag, trade):
    email = f"kf-{tag}-{PID}@kontakt-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"Inhaber {tag}",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    login(c, email)
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "4020", "city": "Linz",
        "contact_person": f"Inhaber {tag}", "company_name": f"Betrieb {tag}", "lang": "de",
        "trades": [trade]})
    assert r.status_code < 400, r.text[:200]
    # Cleared to switch the widget on (migration 100: confirmed address,
    # verified licence, confirmed rates); tests/test_speed_to_lead_db.py
    # covers the refusals.
    c.portal.call(pg.execute, "update users set is_email_verified = true where email = $1", email)
    c.portal.call(pg.execute, "update pro_profiles p set licence_status = 'verified', "
                  "rates_confirmed_at = now() from users u where u.id = p.user_id and u.email = $1", email)
    return email


def login(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code < 400, r.text[:200]


def pub_get(c, key, path, origin):
    return c.get(f"/api/site-open/{key}/{path}", headers={"Origin": origin})


def pub_post(c, key, path, body, origin, ip="198.51.100.1"):
    return c.post(f"/api/site-open/{key}/{path}", content=json.dumps(body),
                  headers={"Origin": origin, "Content-Type": "text/plain;charset=UTF-8",
                           "X-Forwarded-For": ip})


def sid():
    return str(uuid.uuid4())


def q1(sql, *a):
    return c.portal.call(pg.fetchrow, sql, *a)


def n_jobs(pro_id):
    return q1("select count(*) as n from jobs where pro_id = $1", pro_id)["n"]


def by_ref(pro_id, ref):
    return q1("select * from jobs where pro_id = $1 and lead_payload ->> 'reference' = $2", pro_id, ref)


def payload(job_id):
    v = q1("select lead_payload from jobs where id = $1", job_id)["lead_payload"]
    return json.loads(v) if isinstance(v, str) else v


def form(**patch):
    return {"submission_id": sid(), "name": "Clara Kontakt", "email": "clara@kunde.example",
            "zip": "4020", "message": "Bitte Autofolierung anbieten, Termin im April.",
            "consent": True, "website": "", **patch}


with TestClient(entry.app) as c:
    print("\n── migration 095 ──")
    col = q1("select column_default, is_nullable from information_schema.columns "
             "where table_name = 'website_calculators' and column_name = 'mode'")
    check(col is not None and col["is_nullable"] == "NO" and "calculator" in (col["column_default"] or ""),
          "website_calculators.mode exists, not null, default 'calculator'")

    print("\n── settings: a Folierer with no calculator trade ──")
    folie = signup(c, "folie", "painting")
    folie_pro = q1("select p.id::text as id, p.user_id::text as uid from pro_profiles p join users u "
                   "on u.id = p.user_id where u.email = $1", folie)
    c.portal.call(pg.execute, "update pro_profiles set enabled_trades = '{folierung}' where id = $1",
                  folie_pro["id"])
    s = c.get("/api/calculator").json()
    check(s["mode"] == "calculator" and "trades" in s["missing"], f"a new row is a calculator, blocked ({s['missing']})")
    r = c.put("/api/calculator", json={"allowed_origins": [SITE_F], "privacy_url": f"https://{SITE_F}/ds",
                                       "enabled": True})
    check(r.status_code == 422 and "trades" in r.json()["detail"]["missing"],
          "as a calculator it cannot be switched on (no offered trade)")
    r = c.put("/api/calculator", json={"mode": "kontakt"})
    check(r.status_code == 422 and r.json()["detail"]["code"] == "invalid_mode", "an unknown mode: 422")
    r = c.put("/api/calculator", json={"mode": "contact", "allowed_origins": [SITE_F],
                                       "privacy_url": f"https://{SITE_F}/ds", "enabled": True})
    check(r.status_code == 200 and r.json()["mode"] == "contact" and r.json()["enabled"]
          and r.json()["missing"] == [], f"contact mode switches on without a trade ({r.status_code} {r.text[:160]})")
    s = r.json()
    key_f = s["public_key"]
    check(f'data-sm-rechner="{key_f}"' in s["embed_snippet"]
          and "/widget/anfragen.js" in s["embed_snippet"], "the same embed snippet")
    r = c.put("/api/calculator", json={"privacy_url": None})
    check(r.status_code == 422 and r.json()["detail"]["missing"] == ["privacy_url"],
          "a running contact form still needs its privacy URL")

    print("\n── settings: a Maler with both ──")
    maler = signup(c, "maler", "painting")
    maler_pro = q1("select p.id::text as id from pro_profiles p join users u on u.id = p.user_id "
                   "where u.email = $1", maler)
    s_m = c.put("/api/calculator", json={"mode": "both", "allowed_origins": [SITE_M],
                                         "privacy_url": f"https://{SITE_M}/ds", "enabled": True}).json()
    key_m = s_m["public_key"]
    check(s_m["mode"] == "both" and s_m["enabled"] and key_m != key_f, "both, own key")
    c.cookies.clear()

    print("\n── public config ──")
    r = pub_get(c, key_f, "config", ORIGIN_F)
    cfg = r.json()
    check(r.status_code == 200 and cfg["mode"] == "contact" and cfg["contact_form"] is True
          and cfg["available"] is True and cfg["jobs"] == [], f"contact config ({r.status_code} {r.text[:160]})")
    check(cfg["business"]["name"] == "Betrieb folie" and folie_pro["id"] not in r.text
          and folie not in r.text, "the business name, no id, never the login e-mail")
    r = pub_get(c, key_m, "config", ORIGIN_M)
    check(r.status_code == 200 and r.json()["mode"] == "both" and r.json()["jobs"]
          and r.json()["contact_form"], "both: jobs and the form")
    r = pub_get(c, key_f, "jobs/maler.innenanstrich", ORIGIN_F)
    check(r.status_code == 404, "contact mode offers no job")

    print("\n── contact enquiry → lead ──")
    calc_f = c.portal.call(calc_repo.by_key, key_f)
    body1 = form()
    before_f, before_m = n_jobs(folie_pro["id"]), n_jobs(maler_pro["id"])
    r = pub_post(c, key_f, "contact", body1, ORIGIN_F)
    check(r.status_code == 200 and r.json()["ok"]
          and re.fullmatch(r"A-[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}", r.json()["reference"] or ""),
          f"accepted with a short random reference ({r.status_code} {r.text[:200]})")
    check(r.headers.get("access-control-allow-origin") == ORIGIN_F, "CORS for the Folierer's site")
    ref1 = r.json()["reference"]
    job1 = by_ref(folie_pro["id"], ref1)
    check(job1 is not None and job1["status"] == "lead" and job1["source"] == "web"
          and job1["source_ref"] == f"kontakt:{calc_f['id']}", "a web lead marked as the contact form")
    check(job1["title"] == "Kontaktanfrage – Clara Kontakt" and job1["category"] is None
          and job1["description"] == body1["message"] and job1["site_postal_code"] == "4020",
          f"title, no category, message, postcode ({job1['title']})")
    check(n_jobs(folie_pro["id"]) == before_f + 1 and n_jobs(maler_pro["id"]) == before_m,
          "one lead for the Folierer, none for the Maler")
    check(by_ref(maler_pro["id"], ref1) is None, "the reference is not on the Maler's jobs")
    cust = q1("select * from customers where id = $1", job1["customer_id"])
    check(cust["name"] == "Clara Kontakt" and str(cust["pro_id"]) == folie_pro["id"]
          and cust["postal_code"] == "4020", "a new customer of the Folierer")
    p1 = payload(job1["id"])
    check(p1["kind"] == "website_contact" and p1["estimate"] is None and p1["job_key"] is None,
          "payload: contact form, no job, no estimate")
    check(p1["consent"]["given"] and p1["consent"]["version"] == cp.CONSENT_VERSION and p1["consent"]["at"]
          and p1["consent"]["calculator_id"] == str(calc_f["id"]), "the same consent record as the calculator")
    check("198.51.100.1" not in json.dumps(p1), "no IP in the lead")
    check(q1("select count(*) as n from job_estimates where job_id = $1", job1["id"])["n"] == 0,
          "no job_estimates row")
    note = q1("select * from notifications where job_id = $1", job1["id"])
    check(note is not None and str(note["user_id"]) == folie_pro["uid"]
          and "Kontaktanfrage" in note["title"] and "Kontaktformular" in (note["body"] or ""),
          "the Folierer is notified")

    print("\n── idempotent resubmit ──")
    r = pub_post(c, key_f, "contact", body1, ORIGIN_F)
    check(r.status_code == 200 and r.json()["reference"] == ref1
          and n_jobs(folie_pro["id"]) == before_f + 1, "the same submission: same reference, one lead")
    hits_f = q1("select count(*) as n from calculator_hits where calculator_id = $1", calc_f["id"])["n"]
    check(hits_f == 1, f"one rate-limit hit for one lead ({hits_f})")

    print("\n── refusals ──")
    n0 = n_jobs(folie_pro["id"])
    r = pub_post(c, key_f, "contact", form(website="http://spam.example"), ORIGIN_F, ip="198.51.100.2")
    check(r.status_code == 200 and r.json()["reference"] is None, "honeypot: looks accepted, stores nothing")
    r = pub_post(c, key_f, "contact", form(email=None, phone=None), ORIGIN_F, ip="198.51.100.2")
    check(r.status_code == 422 and r.json()["code"] == "contact_required", "no e-mail or phone: 422")
    r = pub_post(c, key_f, "contact", form(message="x" * (cp.CONTACT_MESSAGE_MAX + 1)), ORIGIN_F,
                 ip="198.51.100.2")
    check(r.status_code == 422 and r.json()["field"] == "message", "a message past the cap: 422")
    r = pub_post(c, key_f, "contact", form(message="  "), ORIGIN_F, ip="198.51.100.2")
    check(r.status_code == 422 and r.json()["code"] == "message_required", "no message: 422")
    r = pub_post(c, key_f, "contact", form(consent=False), ORIGIN_F, ip="198.51.100.2")
    check(r.status_code == 422 and r.json()["code"] == "consent_required", "no consent: 422")
    r = pub_post(c, key_f, "contact", form(), ORIGIN_M, ip="198.51.100.2")
    check(r.status_code == 403 and "access-control-allow-origin" not in r.headers,
          "the Maler's site on the Folierer's key: 403")
    r = pub_post(c, key_f, "contact", form(), "https://fremd.test", ip="198.51.100.2")
    check(r.status_code == 403, "an unknown site: 403")
    for bad in ({"message": "Hallo\u0000Welt"}, {"name": "An\u0000na"}, {"message": "Hallo \ud800"}):
        r = pub_post(c, key_f, "contact", form(**bad), ORIGIN_F, ip="198.51.100.2")
        check(r.status_code == 422 and r.json()["code"] == "invalid_contact"
              and r.headers.get("access-control-allow-origin") == ORIGIN_F,
              f"a control character or lone surrogate: 422 with CORS, not 500 ({list(bad)[0]})")
    r = pub_post(c, "Z" * 24, "contact", form(), ORIGIN_F, ip="198.51.100.2")
    check(r.status_code == 404, "an unknown key: 404")
    r = pub_post(c, "kurz", "contact", form(), ORIGIN_F, ip="198.51.100.2")
    check(r.status_code == 404, "a malformed key: 404")
    check(n_jobs(folie_pro["id"]) == n0, "no refused enquiry wrote a lead")
    check(q1("select count(*) as n from calculator_hits where calculator_id = $1", calc_f["id"])["n"] == hits_f,
          "and none cost a rate-limit slot")

    print("\n── rate limit (shared with the calculator's enquiries) ──")
    codes = [pub_post(c, key_f, "contact", form(name=f"R{i}", email=f"r{i}@kunde.example"), ORIGIN_F,
                      ip="198.51.100.9").status_code for i in range(6)]
    check(codes == [200] * 5 + [429], f"5 per hour per address ({codes})")
    r = pub_post(c, key_f, "contact", form(), ORIGIN_F, ip="198.51.100.9")
    check(r.status_code == 429 and r.json()["code"] == "rate_limited" and int(r.headers["retry-after"]) > 0,
          "429 rate_limited with Retry-After")
    # The Maler's "both" widget: a calculator enquiry and a contact one from
    # the same address count against one budget.
    answers = {"wandflaeche": 80, "untergrund": "raufaser", "auftraggeber": "mieter"}
    ip = "198.51.100.40"
    calc_codes = [pub_post(c, key_m, "inquiry", {
        "submission_id": sid(), "job_key": "maler.innenanstrich", "answers": answers,
        "name": f"Q{i}", "email": f"q{i}@kunde.example", "consent": True}, ORIGIN_M, ip=ip).status_code
        for i in range(3)]
    form_codes = [pub_post(c, key_m, "contact", form(name=f"S{i}", email=f"s{i}@kunde.example"),
                           ORIGIN_M, ip=ip).status_code for i in range(3)]
    check(calc_codes == [200] * 3 and form_codes == [200, 200, 429],
          f"both forms share the 5 per hour ({calc_codes} {form_codes})")

    print("\n── the inbox ──")
    login(c, folie)
    lst = c.get("/api/jobs/leads?filter=new&limit=200").json()
    row = next((x for x in lst["leads"] if x["id"] == str(job1["id"])), None)
    check(row is not None, "the contact enquiry is in the Folierer's Anfragen")
    check(row and row["via_contact_form"] is True and row["via_calculator"] is False
          and row["web_form"] == "contact", "marked as the contact form (Kontaktformular)")
    check(row and row["range"] is None and row["leistung"] is None and row["reference"] == ref1,
          "no price, no Leistung, the visitor's reference")
    inq = c.get(f"/api/jobs/{job1['id']}/inquiry").json()
    check(inq["origin"]["kind"] == "website_contact" and inq["origin"]["calculator_id"] == str(calc_f["id"])
          and inq["origin"]["page_origin"] == ORIGIN_F, "the Akte names the contact form and the website")
    check(inq["estimate"] is None and inq["answers"] == [] and inq["message"] == body1["message"]
          and inq["contact"]["zip"] == "4020" and inq["consent"]["given"], "the Akte: message, no estimate")
    r = c.post(f"/api/jobs/{job1['id']}/decline", json={"reason": "Nicht unser Gebiet"})
    check(r.status_code == 200 and r.json()["status"] == "cancelled"
          and q1("select 1 as x from customers where id = $1", job1["customer_id"]) is None,
          "declining works as for the calculator, the unused record goes")

    print("\n── isolation ──")
    login(c, maler)
    mine = {x["id"] for x in c.get("/api/jobs/leads?filter=open&limit=200").json()["leads"]}
    mine |= {x["id"] for x in c.get("/api/jobs/leads?filter=declined&limit=200").json()["leads"]}
    folie_ids = {str(r["id"]) for r in c.portal.call(
        pg.fetch, "select id from jobs where pro_id = $1", folie_pro["id"])}
    check(folie_ids and not (mine & folie_ids), "none of the Folierer's leads in the Maler's Anfragen")
    check(c.get(f"/api/jobs/{job1['id']}/inquiry").status_code == 404, "nor readable by id")
    check(c.post(f"/api/jobs/{job1['id']}/seen").status_code == 404, "nor markable")
    maler_contact = [x for x in c.get("/api/jobs/leads?filter=open&limit=200").json()["leads"]
                     if x["via_contact_form"]]
    check(len(maler_contact) == 2 and all(by_ref(maler_pro["id"], x["reference"]) for x in maler_contact),
          f"the Maler's own two contact enquiries are his ({len(maler_contact)})")

    print("\n── switching modes and off ──")
    login(c, folie)
    # A Leistung stored earlier that the Folierer may no longer offer (hidden
    # in contact mode) does not block saving anything else.
    c.portal.call(pg.execute, "update website_calculators set job_keys = $2 where pro_id = $1",
                  folie_pro["id"], ["maler.innenanstrich"])
    r = c.put("/api/calculator", json={"headline": "Schreiben Sie uns", "job_keys": ["maler.innenanstrich"]})
    check(r.status_code == 200 and r.json()["headline"] == "Schreiben Sie uns",
          f"a stale stored Leistung does not block a save ({r.status_code})")
    r = c.put("/api/calculator", json={"job_keys": ["maler.innenanstrich", "gibt.es.nicht"]})
    check(r.status_code == 422 and r.json()["detail"]["code"] == "job_not_offered",
          "a new Leistung outside the trades is still refused")
    r = c.put("/api/calculator", json={"mode": "calculator"})
    check(r.status_code == 422 and "trades" in r.json()["detail"]["missing"],
          "a running form cannot become a calculator without a trade")
    c.put("/api/calculator", json={"enabled": False})
    r = pub_post(c, key_f, "contact", form(), ORIGIN_F, ip="198.51.100.61")
    check(r.status_code == 404, "switched off: 404")
    r = pub_post(c, key_f, "contact", form(), "https://app.kontakt.test", ip="198.51.100.62")
    check(r.status_code == 404, "the app's preview takes no enquiries while off")
    login(c, maler)
    r = c.put("/api/calculator", json={"mode": "calculator"})
    check(r.status_code == 200 and r.json()["mode"] == "calculator" and r.json()["enabled"],
          "the Maler goes back to the calculator only")
    r = pub_post(c, key_m, "contact", form(), ORIGIN_M, ip="198.51.100.63")
    check(r.status_code == 404 and r.json()["code"] == "contact_not_offered",
          "a calculator-only widget takes no contact enquiries")

print("\nALL PASS" if not fails else f"\n{len(fails)} FAILED: " + "; ".join(fails))
sys.exit(1 if fails else 0)
