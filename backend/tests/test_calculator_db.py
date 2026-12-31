"""Anfragen-Rechner through the real routes and a real database (migration 093).

Two Betriebe, a Maler and an Elektriker, each with a calculator and its own
website: settings, the public widget API (config, questions, estimate,
enquiry), the lead each enquiry becomes, the Anfragen inbox, and the
isolation between the two (R2). Needs a scratch database with migrations
through 093:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_calculator_db.py
"""
from __future__ import annotations

import importlib.util
import asyncio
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

os.environ.setdefault("JWT_SECRET", "rechner-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ["FRONTEND_URL"] = "https://app.rechner.test"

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
SITE_M = "maler-a.test"
SITE_E = "elektrik-b.test"
ORIGIN_M = f"https://www.{SITE_M}"
ORIGIN_E = f"https://{SITE_E}"


def signup(c, tag, trade):
    email = f"rc-{tag}-{PID}@rechner-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"Inhaber {tag}",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    login(c, email)
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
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


def pub_get(c, key, path, origin, **headers):
    return c.get(f"/api/site-open/{key}/{path}", headers={"Origin": origin, **headers})


def pub_post(c, key, path, body, origin, ip="198.51.100.1"):
    return c.post(f"/api/site-open/{key}/{path}", content=json.dumps(body),
                  headers={"Origin": origin, "Content-Type": "text/plain;charset=UTF-8",
                           "X-Forwarded-For": ip})


def sid():
    return str(uuid.uuid4())


def q(sql, *a):
    return c.portal.call(pg.fetch, sql, *a)


def q1(sql, *a):
    return c.portal.call(pg.fetchrow, sql, *a)


def by_ref(pro_id, ref):
    """The lead behind the reference the visitor was told."""
    return q1("select * from jobs where pro_id = $1 and lead_payload ->> 'reference' = $2", pro_id, ref)


def payload(job_id):
    v = q1("select lead_payload from jobs where id = $1", job_id)["lead_payload"]
    return json.loads(v) if isinstance(v, str) else v


with TestClient(entry.app) as c:
    print("\n── settings: the Maler ──")
    maler = signup(c, "maler", "painting")
    r = c.get("/api/calculator")
    check(r.status_code == 200, f"GET creates the calculator ({r.status_code} {r.text[:120]})")
    s = r.json()
    check(s["enabled"] is False and len(s["public_key"]) == 24, "switched off, 24-char key")
    check(s["trades_set"] and {j["trade"] for j in s["available_jobs"]} == {"maler"},
          "available jobs are the Maler's only")
    check(set(s["missing"]) == {"privacy_url", "allowed_origins"}, f"missing listed ({s['missing']})")
    check(f'data-sm-rechner="{s["public_key"]}"' in s["embed_snippet"]
          and "https://app.rechner.test/widget/anfragen.js" in s["embed_snippet"], "embed snippet")
    check('data-name="Betrieb maler"' in s["embed_snippet"] and "data-mail" not in s["embed_snippet"]
          and "data-tel" not in s["embed_snippet"] and maler not in s["embed_snippet"],
          "the snippet carries the name, never the login e-mail before a visitor contact is saved")
    check(s["contact_saved"] is False and s["contact_email"] is None
          and s["contact_suggestion"]["email"] == maler, "the login e-mail is only a suggestion")
    key_m = s["public_key"]
    check(c.get("/api/calculator").json()["public_key"] == key_m, "a second GET keeps the key")

    r = c.put("/api/calculator", json={"enabled": True})
    check(r.status_code == 422 and r.json()["detail"]["code"] == "cannot_enable"
          and set(r.json()["detail"]["missing"]) == {"privacy_url", "allowed_origins"},
          f"enabling without privacy URL and website: 422 ({r.status_code})")
    r = c.put("/api/calculator", json={"allowed_origins": ["https://example.test/x", "kein host"]})
    check(r.status_code == 422 and r.json()["detail"]["code"] == "invalid_origin", "bad domain: 422")
    el_key = cp.offered_jobs(["elektrik"], [], "AT")[0]["key"]
    r = c.put("/api/calculator", json={"job_keys": [el_key]})
    check(r.status_code == 422 and r.json()["detail"]["code"] == "job_not_offered",
          "an Elektrik job in the Maler's selection: 422")
    r = c.put("/api/calculator", json={"allowed_origins": [SITE_M], "privacy_url": f"https://{SITE_M}/datenschutz",
                                       "accent": "#1F6", "headline": "Was kostet Ihr Anstrich?",
                                       "enabled": True})
    check(r.status_code == 200, f"enabled ({r.status_code} {r.text[:160]})")
    s = r.json()
    check(s["allowed_origins"] == [f"https://{SITE_M}", ORIGIN_M], f"www twin stored ({s['allowed_origins']})")
    check(s["accent"] == "#11ff66" and s["missing"] == [], "accent normalised, nothing missing")
    r = c.put("/api/calculator", json={"contact_email": "kein-mail"})
    check(r.status_code == 422 and r.json()["detail"]["code"] == "invalid_contact_email", "bad visitor e-mail: 422")
    r = c.put("/api/calculator", json={"contact_email": " Anfragen@Maler-A.test ", "contact_phone": "+43 1 234 56"})
    s = r.json()
    check(r.status_code == 200 and s["contact_saved"] and s["contact_email"] == "anfragen@maler-a.test"
          and 'data-mail="anfragen@maler-a.test"' in s["embed_snippet"]
          and 'data-tel="+43 1 234 56"' in s["embed_snippet"], "the saved visitor contact goes into the snippet")
    r = c.put("/api/calculator", json={"job_keys": ["maler.innenanstrich"]})
    check(r.status_code == 200 and r.json()["missing"] == [], "a selection with an offered job")
    r = c.put("/api/calculator", json={"allowed_origins": []})
    check(r.status_code == 422, "removing the last website from a running calculator: 422")
    maler_pro = q1("select p.id::text as id, p.user_id::text as uid from pro_profiles p join users u "
                   "on u.id = p.user_id where u.email = $1", maler)

    print("\n── settings: the Elektriker ──")
    elek = signup(c, "elektrik", "electrical")
    s_e = c.put("/api/calculator", json={"allowed_origins": [f"https://{SITE_E}"],
                                         "privacy_url": f"https://{SITE_E}/ds", "enabled": True}).json()
    key_e = s_e["public_key"]
    check(key_e != key_m and {j["trade"] for j in s_e["available_jobs"]} == {"elektrik"},
          "own key, own trade")
    check(s_e["contact_saved"] is False and elek not in s_e["embed_snippet"], "nothing published unsaved")
    elek_pro = q1("select p.id::text as id from pro_profiles p join users u on u.id = p.user_id "
                  "where u.email = $1", elek)
    # This test sends far more than the trial's 10 enquiries: both businesses
    # on a plan with the widget (migration 098; held enquiries are
    # tests/test_plans_db.py's subject).
    c.portal.call(pg.execute, "update pro_profiles set plan = 'team_plus', plan_status = 'active' "
                  "where id = any($1::uuid[])", [maler_pro["id"], elek_pro["id"]])
    c.cookies.clear()

    print("\n── public config and questions ──")
    r = pub_get(c, key_m, "config?lang=de", ORIGIN_M)
    cfg = r.json()
    check(r.status_code == 200 and r.headers.get("access-control-allow-origin") == ORIGIN_M,
          f"config from the Maler's site ({r.status_code})")
    check("access-control-allow-credentials" not in r.headers, "no credentials header")
    check(cfg["business"]["name"] == "Betrieb maler" and cfg["available"]
          and {j["trade"] for j in cfg["jobs"]} == {"maler"}, "Maler's name and jobs only")
    check(maler_pro["id"] not in r.text, "no business id in the answer")
    check(cfg["business"]["email"] == "anfragen@maler-a.test" and cfg["business"]["phone"] == "+43 1 234 56"
          and maler not in r.text, "config: only the saved visitor contact, never the login e-mail")
    r = pub_get(c, key_m, "config", f"https://{SITE_E}")
    check(r.status_code == 403 and "access-control-allow-origin" not in r.headers,
          "the Elektriker's site on the Maler's key: 403")
    r = pub_get(c, key_e, "config", ORIGIN_M)
    check(r.status_code == 403, "the Maler's site on the Elektriker's key: 403")
    r = pub_get(c, key_e, "config", ORIGIN_E)
    check(r.status_code == 200 and r.json()["business"]["email"] is None
          and r.json()["business"]["phone"] is None and elek not in r.text,
          "no visitor contact saved: none shown, and never the login e-mail")
    r = pub_get(c, key_m, "jobs/maler.innenanstrich?lang=en", ORIGIN_M)
    check(r.status_code == 200 and any(x["required"] for x in r.json()["questions"]), "questions")
    r = pub_get(c, key_m, f"jobs/{el_key}", ORIGIN_M)
    check(r.status_code == 404 and r.json()["code"] == "job_not_offered", "Elektrik job on Maler key: 404")

    print("\n── estimate ──")
    answers = {"wandflaeche": 80, "untergrund": "raufaser", "auftraggeber": "mieter"}
    r = pub_post(c, key_m, "estimate", {"job_key": "maler.innenanstrich", "answers": answers,
                                        "website": ""}, ORIGIN_M)
    est = r.json()
    check(r.status_code == 200 and est["price_available"] and est["estimate_ref"],
          f"priced ({r.status_code} {r.text[:200]})")
    check(est["low_gross"] % 10 == 0 and est["high_gross"] > est["low_gross"], "rounded gross range")
    check("rate_key" not in r.text and "unit_price" not in r.text, "no unit prices or rate keys")
    r = pub_post(c, key_m, "estimate", {"job_key": el_key, "answers": {}}, ORIGIN_M)
    check(r.status_code == 404, "the Maler key cannot price an Elektrik job")
    r = pub_post(c, key_m, "estimate", {"job_key": "maler.innenanstrich",
                                        "answers": {**answers, "wandflaeche": 100_000}}, ORIGIN_M)
    check(r.status_code == 200 and r.json()["price_available"] is False and r.json()["high_gross"] is None
          and r.json()["estimate_ref"] is None, f"100 000 m²: past the cap, price after a visit ({r.text[:160]})")

    print("\n── enquiry → lead ──")
    sub1 = sid()
    body1 = {"submission_id": sub1, "job_key": "maler.innenanstrich", "answers": answers,
             "estimate_ref": est["estimate_ref"], "name": "Anna Muster",
             "email": "anna@kunde.example", "phone": "+43 660 1234567", "street": "Gasse 1",
             "zip": "1100", "city": "Wien", "message": "Bitte im März.", "consent": True,
             "website": ""}
    r = pub_post(c, key_m, "inquiry", {**body1, "consent": False}, ORIGIN_M)
    check(r.status_code == 422 and r.json()["code"] == "consent_required", "no consent: 422")
    r = pub_post(c, key_m, "inquiry", {**body1, "email": None, "phone": None}, ORIGIN_M)
    check(r.status_code == 422 and r.json()["code"] == "contact_required", "no e-mail or phone: 422")
    r = pub_post(c, key_m, "inquiry", body1, ORIGIN_M)
    check(r.status_code == 200 and r.json()["ok"]
          and re.fullmatch(r"A-[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}", r.json()["reference"] or ""),
          f"accepted with a short random reference ({r.status_code} {r.text[:200]})")
    ref1 = r.json()["reference"]
    job1 = by_ref(maler_pro["id"], ref1)
    check(job1 is not None and job1["job_number"] != ref1 and job1["job_number"] not in r.text,
          "the reference is not the job number, and the job number is not in the answer")
    check(job1 is not None and job1["status"] == "lead" and job1["source"] == "web", "a lead from the web")
    calc_m = c.portal.call(calc_repo.by_key, key_m)
    check(job1["source_ref"] == f"rechner:{calc_m['id']}", "source_ref names the calculator")
    check(job1["title"].startswith("Innenanstrich") and job1["title"].endswith("– Anna Muster"),
          f"title ({job1['title']})")
    check(job1["category"] == "maler" and job1["description"] == "Bitte im März."
          and job1["site_city"] == "Wien" and job1["site_postal_code"] == "1100", "category, message, site")
    check(job1["lead_captured_at"] is not None and job1["lead_seen_at"] is None, "captured, not yet seen")
    cust1 = q1("select * from customers where id = $1", job1["customer_id"])
    check(cust1["name"] == "Anna Muster" and cust1["email"] == "anna@kunde.example"
          and str(cust1["pro_id"]) == maler_pro["id"], "a new customer of the Maler")
    p1 = payload(job1["id"])
    check(p1["estimate"]["shown_price_known"] is True
          and p1["estimate"]["shown"]["low_gross"] == est["low_gross"], "the range shown is recorded")
    check(p1["consent"]["version"] == cp.CONSENT_VERSION and p1["consent"]["at"]
          and p1["consent"]["calculator_id"] == str(calc_m["id"]), "consent record")
    check("198.51.100.1" not in json.dumps(p1), "no IP in the lead")
    est_row = q1("select * from job_estimates where job_id = $1", job1["id"])
    check(est_row is not None and est_row["source"] == "web" and est_row["job_key"] == "maler.innenanstrich"
          and est_row["trade"] == "maler", "job_estimates row linked, source web")
    note = q1("select n.* from notifications n where n.job_id = $1", job1["id"])
    check(note is not None and note["link_to"] == f"/anfragen/{job1['id']}"
          and str(note["user_id"]) == maler_pro["uid"] and note["title"].startswith("Neue Anfrage über Ihre Website"),
          "the Maler is notified with a deep link")

    n_before = q1("select count(*) as n from jobs where pro_id = $1", maler_pro["id"])["n"]
    r = pub_post(c, key_m, "inquiry", body1, ORIGIN_M)
    n_after = q1("select count(*) as n from jobs where pro_id = $1", maler_pro["id"])["n"]
    check(r.status_code == 200 and r.json()["reference"] == ref1 and n_after == n_before,
          "a resubmit returns the same reference and writes nothing")

    print("\n── the price shown is only believed when the ref fits ──")
    forged = est["estimate_ref"][:-3] + ("AAA" if not est["estimate_ref"].endswith("AAA") else "BBB")
    r = pub_post(c, key_m, "inquiry", {**body1, "submission_id": sid(), "estimate_ref": forged,
                                       "email": "bert@kunde.example", "name": "Bert"}, ORIGIN_M,
                 ip="198.51.100.2")
    jb = by_ref(maler_pro["id"], r.json()["reference"])
    pb = payload(jb["id"])
    check(pb["estimate"]["shown_price_known"] is False and pb["estimate"]["recomputed"],
          "a tampered ref: shown price unknown, recomputed range stored")
    r = pub_post(c, key_m, "inquiry", {**body1, "submission_id": sid(), "answers": {**answers, "wandflaeche": 200},
                                       "email": "carl@kunde.example", "name": "Carl"}, ORIGIN_M,
                 ip="198.51.100.2")
    pc = payload(by_ref(maler_pro["id"], r.json()["reference"])["id"])
    check(pc["estimate"]["shown_price_known"] is False, "other answers than the ref's: not believed")
    # A ref from the Maler on the Elektriker's calculator.
    r = pub_post(c, key_e, "inquiry", {"submission_id": sid(), "job_key": el_key, "answers": {},
                                       "estimate_ref": est["estimate_ref"], "name": "Dora",
                                       "phone": "+43 660 7654321", "consent": True}, ORIGIN_E,
                 ip="198.51.100.3")
    check(r.status_code in (200, 422), f"Elektriker enquiry ({r.status_code} {r.text[:160]})")
    if r.status_code == 200:
        je = by_ref(elek_pro["id"], r.json()["reference"])
        check(je is not None and payload(je["id"])["estimate"]["shown_price_known"] is False,
              "the Maler's ref is not believed on the Elektriker's key")
        check(je["category"] == "elektrik", "the Elektriker's lead is an Elektrik job")

    print("\n── an existing customer is suggested, never merged ──")
    r = pub_post(c, key_m, "inquiry", {**body1, "submission_id": sid(), "estimate_ref": None,
                                       "message": "Noch eine Frage"}, ORIGIN_M, ip="198.51.100.4")
    job2 = by_ref(maler_pro["id"], r.json()["reference"])
    check(job2["customer_id"] != job1["customer_id"], "a second record, not the first customer")
    check(str(job2["lead_merge_customer_id"]) == str(job1["customer_id"]), "the first customer is the suggestion")

    print("\n── rate limit ──")
    codes = [pub_post(c, key_m, "inquiry", {**body1, "submission_id": sid(), "name": f"R{i}",
                                            "email": f"r{i}@kunde.example"}, ORIGIN_M,
                      ip="198.51.100.9").status_code for i in range(6)]
    check(codes[:5] == [200] * 5 and codes[5] == 429, f"5 enquiries per hour per address ({codes})")

    print("\n── rate limit under parallel requests ──")
    # 20 enquiries from one address at the same time: the check and the
    # record are one step (advisory lock + count + insert in the lead's own
    # transaction), so no more than 5 become leads.
    os.environ["DB_ACQUIRE_TIMEOUT"] = "120"
    n_leads_before = q1("select count(*) as n from jobs where pro_id = $1", maler_pro["id"])["n"]

    async def burst():
        import httpx
        transport = httpx.ASGITransport(app=entry.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
            async def one(i):
                r = await ac.post(f"/api/site-open/{key_m}/inquiry", content=json.dumps(
                    {**body1, "submission_id": sid(), "name": f"P{i}", "email": f"p{i}@kunde.example",
                     "estimate_ref": None}),
                    headers={"Origin": ORIGIN_M, "Content-Type": "text/plain;charset=UTF-8",
                             "X-Forwarded-For": "2001:db8:77:1::" + format(i + 1, "x")})
                return r.status_code, r.json().get("code")
            return await asyncio.gather(*(one(i) for i in range(20)))

    res = c.portal.call(burst)
    ok = [x for x in res if x[0] == 200]
    limited = [x for x in res if x[0] == 429 and x[1] == "rate_limited"]
    n_leads_after = q1("select count(*) as n from jobs where pro_id = $1", maler_pro["id"])["n"]
    check(len(ok) == 5 and len(limited) == 15 and n_leads_after - n_leads_before == 5,
          f"20 parallel enquiries from one /64: 5 leads, 15 × 429 ({sorted(res)}, "
          f"{n_leads_after - n_leads_before} leads)")
    hits = q1("select count(*) as n from calculator_hits where calculator_id = $1 and kind = 'inquiry'",
              calc_m["id"])["n"]
    web_leads_n = q1("select count(*) as n from jobs where source_ref = $1", f"rechner:{calc_m['id']}")["n"]
    check(hits == web_leads_n, f"one hit per accepted enquiry, none for refused ones ({hits} / {web_leads_n})")

    print("\n── the inbox ──")
    login(c, maler)
    r = c.get("/api/jobs/leads?filter=new")
    lst = r.json()
    ids = {x["id"] for x in lst["leads"]}
    check(r.status_code == 200 and str(job1["id"]) in ids, f"the lead is in the Maler's Anfragen ({r.status_code})")
    row = next(x for x in lst["leads"] if x["id"] == str(job1["id"]))
    check(row["via_calculator"] and row["customer"]["name"] == "Anna Muster" and row["city"] == "Wien"
          and row["range"]["low_gross"] == est["low_gross"] and row["is_new"], "list row")
    row2 = next(x for x in lst["leads"] if x["id"] == str(job2["id"]))
    check(row2["merge_suggestion"] and row2["merge_suggestion"]["customer_id"] == str(job1["customer_id"]),
          "merge suggestion in the list")
    new_before = c.get("/api/jobs/leads/counts").json()["new"]
    r = c.get(f"/api/jobs/{job1['id']}/inquiry")
    inq = r.json()
    check(r.status_code == 200 and inq["contact"]["email"] == "anna@kunde.example"
          and inq["message"] == "Bitte im März." and inq["consent"]["at"]
          and any(a["key"] == "wandflaeche" for a in inq["answers"])
          and inq["estimate"]["job_key"] == "maler.innenanstrich"
          and inq["estimate"]["answers"].get("wandflaeche") == 80, "the Anfrage-Akte")
    r = c.post(f"/api/jobs/{job1['id']}/seen")
    check(r.status_code == 200 and r.json()["seen_at"], "marked seen")
    check(c.get("/api/jobs/leads/counts").json()["new"] == new_before - 1, "badge count drops")
    r = c.post(f"/api/jobs/{job2['id']}/merge-customer", json={"customer_id": str(job1["customer_id"])})
    check(r.status_code == 200 and r.json()["deleted_customer_id"] == str(job2["customer_id"]),
          f"merged, the empty record deleted ({r.status_code} {r.text[:160]})")
    check(str(q1("select customer_id from jobs where id = $1", job2["id"])["customer_id"]) == str(job1["customer_id"]),
          "the lead now belongs to the existing customer")
    r = c.post(f"/api/jobs/{job2['id']}/decline", json={"reason": "Kein Termin frei"})
    check(r.status_code == 200 and r.json()["status"] == "cancelled", "declined")
    dec = c.get("/api/jobs/leads?filter=declined").json()
    check(any(x["id"] == str(job2["id"]) and x["decline_reason"] == "Kein Termin frei" for x in dec["leads"])
          and not any(x["id"] == str(job2["id"]) for x in c.get("/api/jobs/leads?filter=open").json()["leads"]),
          "it left the open list for the declined one")
    check(c.post(f"/api/jobs/{job2['id']}/decline", json={}).status_code == 409, "declining twice: 409")

    print("\n── paging ──")
    total_open = c.get("/api/jobs/leads?filter=open").json()["total"]
    p1 = c.get("/api/jobs/leads?filter=open&limit=2&offset=0").json()
    p2 = c.get("/api/jobs/leads?filter=open&limit=2&offset=2").json()
    ids1, ids2 = [x["id"] for x in p1["leads"]], [x["id"] for x in p2["leads"]]
    check(total_open >= 4 and p1["total"] == total_open and len(ids1) == 2 and len(ids2) == 2
          and not set(ids1) & set(ids2), f"limit/offset pages do not overlap ({total_open})")
    everything = []
    off = 0
    while True:
        pg_ = c.get(f"/api/jobs/leads?filter=open&limit=3&offset={off}").json()["leads"]
        if not pg_:
            break
        everything += [x["id"] for x in pg_]
        off += 3
    check(len(everything) == total_open == len(set(everything)), "paging through reaches every lead once")
    check(c.get("/api/jobs/leads?filter=open&offset=-1").status_code == 422, "a negative offset: 422")
    row1 = next(x for x in c.get("/api/jobs/leads?filter=open&limit=200").json()["leads"]
                if x["id"] == str(job1["id"]))
    check(row1["reference"] == ref1, "the row carries the visitor's reference")

    print("\n── declining a website enquiry ──")
    r = pub_post(c, key_m, "inquiry", {**body1, "submission_id": sid(), "name": "Dora Decline",
                                       "email": "dora@kunde.example", "phone": None,
                                       "estimate_ref": None}, ORIGIN_M, ip="198.51.100.31")
    jd = by_ref(maler_pro["id"], r.json()["reference"])
    cust_d = str(jd["customer_id"])
    r = c.post(f"/api/jobs/{jd['id']}/decline", json={"reason": "Zu weit weg"})
    after_d = q1("select status::text as status, lead_declined_at, lead_decline_reason, customer_id "
                 "from jobs where id = $1", jd["id"])
    check(r.status_code == 200 and after_d["status"] == "cancelled" and after_d["lead_declined_at"]
          and after_d["lead_decline_reason"] == "Zu weit weg", "cancelled and stamped together")
    check(after_d["customer_id"] is None
          and q1("select 1 as x from customers where id = $1", cust_d) is None,
          "the customer record the enquiry created is deleted")
    check(r.json()["customer"]["name"] == "Dora Decline", "the declined row still names the person")
    inq_d = c.get(f"/api/jobs/{jd['id']}/inquiry").json()
    check(inq_d["contact"]["email"] == "dora@kunde.example" and inq_d["declined_at"],
          "the Akte keeps what the visitor typed")
    # A web lead whose customer is used elsewhere keeps it.
    r = pub_post(c, key_m, "inquiry", {**body1, "submission_id": sid(), "name": "Emil Keep",
                                       "email": "emil@kunde.example", "estimate_ref": None},
                 ORIGIN_M, ip="198.51.100.32")
    jk = by_ref(maler_pro["id"], r.json()["reference"])
    other = c.post("/api/jobs", json={"title": "Zweiter Auftrag", "customer_id": str(jk["customer_id"])})
    check(other.status_code < 400, f"a second job for the same customer ({other.status_code} {other.text[:120]})")
    r = c.post(f"/api/jobs/{jk['id']}/decline", json={})
    check(r.status_code == 200 and str(q1("select customer_id from jobs where id = $1", jk["id"])["customer_id"])
          == str(jk["customer_id"]) and q1("select 1 as x from customers where id = $1", jk["customer_id"]),
          "a customer used elsewhere is kept, and the lead keeps it")

    print("\n── a customer who already got a quote is not merged ──")
    r = pub_post(c, key_m, "inquiry", {**body1, "submission_id": sid(), "estimate_ref": None,
                                       "message": "Dritte Anfrage"}, ORIGIN_M, ip="198.51.100.33")
    jq = by_ref(maler_pro["id"], r.json()["reference"])
    inq_q = c.get(f"/api/jobs/{jq['id']}/inquiry").json()
    check(inq_q["merge_suggestion"] is not None and inq_q["customer_locked"] is False, "suggested at first")
    c.portal.call(pg.execute, "insert into quotes (pro_id, job_id, customer_id, status, quote_number) "
                  "values ($1, $2, $3, 'sent', $4)", maler_pro["id"], jq["id"], jq["customer_id"],
                  f"T-{PID}")
    inq_q = c.get(f"/api/jobs/{jq['id']}/inquiry").json()
    check(inq_q["merge_suggestion"] is None and inq_q["customer_locked"] is True,
          "after a sent quote the suggestion is gone")
    r = c.post(f"/api/jobs/{jq['id']}/merge-customer", json={"customer_id": str(job1["customer_id"])})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "customer_locked"
          and "Angebot" in r.json()["detail"]["message"], f"merging anyway: 409 with the reason ({r.status_code})")

    print("\n── a sent quote moves the enquiry on ──")
    r = pub_post(c, key_m, "inquiry", {**body1, "submission_id": sid(), "name": "Quirin Quote",
                                       "email": "quirin@kunde.example", "estimate_ref": None},
                 ORIGIN_M, ip="198.51.100.34")
    jqq = by_ref(maler_pro["id"], r.json()["reference"])
    r = c.post("/api/quotes", json={"job_id": str(jqq["id"]), "title": "Innenanstrich",
                                    "lines": [{"description": "Wände streichen", "quantity": 80,
                                               "unit": "m²", "unit_price": 12}]})
    check(r.status_code == 201, f"a draft quote on the lead ({r.status_code} {r.text[:160]})")
    qid = r.json()["id"]
    open_ids = {x["id"] for x in c.get("/api/jobs/leads?filter=open&limit=200").json()["leads"]}
    check(str(jqq["id"]) in open_ids and q1("select status::text as s from jobs where id = $1", jqq["id"])["s"] == "lead",
          "a draft leaves it a lead, under Offen")
    r = c.post(f"/api/quotes/{qid}/send")
    check(r.status_code == 200, f"sent ({r.status_code} {r.text[:160]})")
    check(q1("select status::text as s from jobs where id = $1", jqq["id"])["s"] == "quoted",
          "sending moves the job from lead to quoted")
    open_ids = {x["id"] for x in c.get("/api/jobs/leads?filter=open&limit=200").json()["leads"]}
    check(str(jqq["id"]) not in open_ids, "and it leaves the open enquiries")
    # A job further along is not set back.
    jacc = c.post("/api/jobs", json={"title": "Schon beauftragt", "customer_id": str(jqq["customer_id"])}).json()
    c.portal.call(pg.execute, "update jobs set status = 'accepted' where id = $1", jacc["id"])
    r = c.post("/api/quotes", json={"job_id": jacc["id"], "lines": [{"description": "Mehr", "quantity": 1,
                                                                    "unit": "Stk", "unit_price": 50}]})
    c.post(f"/api/quotes/{r.json()['id']}/send")
    check(q1("select status::text as s from jobs where id = $1", jacc["id"])["s"] == "accepted",
          "a job past lead keeps its status when a quote is sent")

    print("\n── isolation in the inbox ──")
    login(c, elek)
    mine = {x["id"] for x in c.get("/api/jobs/leads?filter=open").json()["leads"]}
    check(str(job1["id"]) not in mine, "the Maler's lead is not in the Elektriker's Anfragen")
    check(c.get(f"/api/jobs/{job1['id']}/inquiry").status_code == 404, "nor readable by id")
    check(c.post(f"/api/jobs/{job1['id']}/seen").status_code == 404, "nor markable")
    check(c.post(f"/api/jobs/{job1['id']}/merge-customer",
                 json={"customer_id": str(job1["customer_id"])}).status_code == 404, "nor mergeable")
    check(c.post(f"/api/jobs/{job1['id']}/decline", json={}).status_code == 404, "nor declinable")
    mine_all = [x["id"] for x in c.get("/api/jobs/leads?filter=open&limit=200&offset=0").json()["leads"]]
    check(str(job1["id"]) not in mine_all, "paging never reaches another business's leads")

    print("\n── switched off and rotated keys ──")
    s_e2 = c.post("/api/calculator/rotate-key").json()
    check(s_e2["public_key"] != key_e, "rotated")
    check(pub_get(c, key_e, "config", ORIGIN_E).status_code == 404, "the old key answers 404")
    check(pub_get(c, s_e2["public_key"], "config", ORIGIN_E).status_code == 200, "the new key works")
    c.put("/api/calculator", json={"enabled": False})
    check(pub_get(c, s_e2["public_key"], "config", ORIGIN_E).status_code == 404, "switched off: 404")
    r = pub_get(c, s_e2["public_key"], "config", "https://app.rechner.test")
    check(r.status_code == 200 and r.json()["preview"] is True, "the app's preview still reads it")

    print("\n── a trade switched off later ──")
    c.portal.call(pg.execute, "update pro_profiles set enabled_trades = '{}' where id = $1", maler_pro["id"])
    # Written straight into the table, so nothing cleared the widget's
    # cache (W3, services/widget_cache): the website would see the change
    # within TTL_LIVE seconds. The routes that change trades clear it.
    from services import widget_cache
    widget_cache.invalidate_pro(maler_pro["id"])
    r = pub_get(c, key_m, "config", ORIGIN_M)
    check(r.status_code == 200 and r.json()["available"] is False
          and r.json()["unavailable_reason"] == "no_trades" and r.json()["jobs"] == [], "no trades: not available")
    r = pub_post(c, key_m, "estimate", {"job_key": "maler.innenanstrich", "answers": answers}, ORIGIN_M,
                 ip="198.51.100.20")
    check(r.status_code == 404, "and nothing is priced")
    c.portal.call(pg.execute, "update pro_profiles set enabled_trades = '{maler}' where id = $1", maler_pro["id"])

    print("\n── switching on needs an offered trade and an offered job ──")
    login(c, maler)
    c.portal.call(pg.execute, "update pro_profiles set enabled_trades = '{folierung}' where id = $1", maler_pro["id"])
    s = c.get("/api/calculator").json()
    check("trades" in s["missing"], f"a trade the calculator cannot offer is no trade ({s['missing']})")
    r = c.put("/api/calculator", json={"enabled": True})
    check(r.status_code == 422 and "trades" in r.json()["detail"]["missing"], "and cannot be switched on")
    c.portal.call(pg.execute, "update pro_profiles set enabled_trades = '{elektrik}' where id = $1", maler_pro["id"])
    s = c.get("/api/calculator").json()
    check(s["missing"] == ["no_jobs"], f"a selection with no job on offer: no_jobs ({s['missing']})")
    r = c.put("/api/calculator", json={"enabled": True})
    check(r.status_code == 422 and r.json()["detail"]["missing"] == ["no_jobs"], "no_jobs blocks switching on")
    c.portal.call(pg.execute, "update pro_profiles set enabled_trades = '{maler}' where id = $1", maler_pro["id"])
    check(c.get("/api/calculator").json()["missing"] == [], "the Maler's trade back: nothing missing")

    print("\n── purge ──")
    c.portal.call(pg.execute, "insert into calculator_hits (calculator_id, kind, ip_hash, created_at) "
                  "values ($1, 'estimate', 'x', now() - interval '3 days')", calc_m["id"])
    n = c.portal.call(calc_repo.purge_hits, 2)
    left = q1("select count(*) as n from calculator_hits where created_at < now() - interval '2 days'")["n"]
    check(n >= 1 and left == 0, f"hits older than 2 days are purged ({n})")

print("\nALL PASS" if not fails else f"\n{len(fails)} FAILED: " + "; ".join(fails))
sys.exit(1 if fails else 0)
