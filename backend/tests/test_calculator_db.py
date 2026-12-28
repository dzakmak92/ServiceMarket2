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
import json
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "rechner-local-only-not-a-secret")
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
    elek_pro = q1("select p.id::text as id from pro_profiles p join users u on u.id = p.user_id "
                  "where u.email = $1", elek)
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
    r = pub_get(c, key_m, "config", f"https://{SITE_E}")
    check(r.status_code == 403 and "access-control-allow-origin" not in r.headers,
          "the Elektriker's site on the Maler's key: 403")
    r = pub_get(c, key_e, "config", ORIGIN_M)
    check(r.status_code == 403, "the Maler's site on the Elektriker's key: 403")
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
    check(r.status_code == 200 and r.json()["ok"] and r.json()["reference"].startswith("A-"),
          f"accepted ({r.status_code} {r.text[:200]})")
    ref1 = r.json()["reference"]
    job1 = q1("select * from jobs where pro_id = $1 and job_number = $2", maler_pro["id"], ref1)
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
    jb = q1("select id from jobs where pro_id = $1 and job_number = $2", maler_pro["id"], r.json()["reference"])
    pb = payload(jb["id"])
    check(pb["estimate"]["shown_price_known"] is False and pb["estimate"]["recomputed"],
          "a tampered ref: shown price unknown, recomputed range stored")
    r = pub_post(c, key_m, "inquiry", {**body1, "submission_id": sid(), "answers": {**answers, "wandflaeche": 200},
                                       "email": "carl@kunde.example", "name": "Carl"}, ORIGIN_M,
                 ip="198.51.100.2")
    pc = payload(q1("select id from jobs where pro_id = $1 and job_number = $2",
                    maler_pro["id"], r.json()["reference"])["id"])
    check(pc["estimate"]["shown_price_known"] is False, "other answers than the ref's: not believed")
    # A ref from the Maler on the Elektriker's calculator.
    r = pub_post(c, key_e, "inquiry", {"submission_id": sid(), "job_key": el_key, "answers": {},
                                       "estimate_ref": est["estimate_ref"], "name": "Dora",
                                       "phone": "+43 660 7654321", "consent": True}, ORIGIN_E,
                 ip="198.51.100.3")
    check(r.status_code in (200, 422), f"Elektriker enquiry ({r.status_code} {r.text[:160]})")
    if r.status_code == 200:
        je = q1("select * from jobs where job_number = $1 and pro_id = $2", r.json()["reference"], elek_pro["id"])
        check(je is not None and payload(je["id"])["estimate"]["shown_price_known"] is False,
              "the Maler's ref is not believed on the Elektriker's key")
        check(je["category"] == "elektrik", "the Elektriker's lead is an Elektrik job")

    print("\n── an existing customer is suggested, never merged ──")
    r = pub_post(c, key_m, "inquiry", {**body1, "submission_id": sid(), "estimate_ref": None,
                                       "message": "Noch eine Frage"}, ORIGIN_M, ip="198.51.100.4")
    job2 = q1("select * from jobs where pro_id = $1 and job_number = $2", maler_pro["id"], r.json()["reference"])
    check(job2["customer_id"] != job1["customer_id"], "a second record, not the first customer")
    check(str(job2["lead_merge_customer_id"]) == str(job1["customer_id"]), "the first customer is the suggestion")

    print("\n── rate limit ──")
    codes = [pub_post(c, key_m, "inquiry", {**body1, "submission_id": sid(), "name": f"R{i}",
                                            "email": f"r{i}@kunde.example"}, ORIGIN_M,
                      ip="198.51.100.9").status_code for i in range(6)]
    check(codes[:5] == [200] * 5 and codes[5] == 429, f"5 enquiries per hour per address ({codes})")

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

    print("\n── isolation in the inbox ──")
    login(c, elek)
    mine = {x["id"] for x in c.get("/api/jobs/leads?filter=open").json()["leads"]}
    check(str(job1["id"]) not in mine, "the Maler's lead is not in the Elektriker's Anfragen")
    check(c.get(f"/api/jobs/{job1['id']}/inquiry").status_code == 404, "nor readable by id")
    check(c.post(f"/api/jobs/{job1['id']}/seen").status_code == 404, "nor markable")
    check(c.post(f"/api/jobs/{job1['id']}/merge-customer",
                 json={"customer_id": str(job1["customer_id"])}).status_code == 404, "nor mergeable")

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
    r = pub_get(c, key_m, "config", ORIGIN_M)
    check(r.status_code == 200 and r.json()["available"] is False
          and r.json()["unavailable_reason"] == "no_trades" and r.json()["jobs"] == [], "no trades: not available")
    r = pub_post(c, key_m, "estimate", {"job_key": "maler.innenanstrich", "answers": answers}, ORIGIN_M,
                 ip="198.51.100.20")
    check(r.status_code == 404, "and nothing is priced")
    c.portal.call(pg.execute, "update pro_profiles set enabled_trades = '{maler}' where id = $1", maler_pro["id"])

    print("\n── purge ──")
    c.portal.call(pg.execute, "insert into calculator_hits (calculator_id, kind, ip_hash, created_at) "
                  "values ($1, 'estimate', 'x', now() - interval '3 days')", calc_m["id"])
    n = c.portal.call(calc_repo.purge_hits, 2)
    left = q1("select count(*) as n from calculator_hits where created_at < now() - interval '2 days'")["n"]
    check(n >= 1 and left == 0, f"hits older than 2 days are purged ({n})")

print("\nALL PASS" if not fails else f"\n{len(fails)} FAILED: " + "; ".join(fails))
sys.exit(1 if fails else 0)
