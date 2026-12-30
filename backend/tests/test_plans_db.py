"""Plans, trial and paywalls through the real routes and a real database
(go-live package P5, migration 098).

Covers: a new business is in the trial; 10 per section and 402 at the 11th;
Storno and payments at the limit; the 11th website enquiry held, invisible
and released on activation; the held-enquiry purge and its timing; a
business whose trial ended is read-only (every mounted mutating route is
walked: allowlisted or refused) and can still export; Solo / Team / Plus
gating; the admin's activate / extend / end and plan requests; non-admins
403; isolation between businesses; admins never limited. Needs a scratch
database with migrations through 098:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_plans_db.py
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

PID = os.getpid()
OWNER = f"plans-owner-{PID}@plans-local.example.com"
os.environ.setdefault("JWT_SECRET", "plans-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ["ADMIN_EMAILS"] = OWNER                # read when auth is imported
os.environ["PURGE_SECRET"] = "plans-local-purge-not-a-secret"
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ["FRONTEND_URL"] = "https://app.plans.test"

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import plans  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


PW = "Sichergenug!23"
LINE = [{"kind": "labor", "description": "Prüfung", "qty": 1, "unit": "Stk", "unit_price": 149.5}]
SERVICE = {"service_date_start": "2026-12-01"}
SITES = {}
_ip = [0]


def detail(r):
    try:
        return json.dumps(r.json())[:220]
    except Exception:  # noqa: BLE001
        return r.text[:220]


class As:
    """One signed-in browser on the shared client (one event loop)."""

    def __init__(self, c, email):
        self.c, self.email = c, email
        c.cookies.clear()
        r = c.post("/api/auth/login", json={"email": email, "password": PW})
        assert r.status_code < 400, detail(r)
        self.cookies = dict(c.cookies)

    def __getattr__(self, verb):
        def call(*a, **kw):
            self.c.cookies.clear()
            for k, v in self.cookies.items():
                self.c.cookies.set(k, v)
            return getattr(self.c, verb)(*a, **kw)
        return call


def register(c, tag, onboard=True):
    email = f"plans-{tag}-{PID}@plans-local.example.com" if tag != "owner" else OWNER
    c.cookies.clear()
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"Inhaber {tag}",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, detail(r)
    if onboard:
        c.post("/api/auth/login", json={"email": email, "password": PW})
        r = c.post("/api/auth/onboarding", json={
            "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
            "contact_person": f"Inhaber {tag}", "company_name": f"Betrieb {tag}", "lang": "de",
            "trades": ["painting"]})
        assert r.status_code < 400, detail(r)
    return email


def q(sql, *a):
    return c.portal.call(pg.fetch, sql, *a)


def q1(sql, *a):
    return c.portal.call(pg.fetchrow, sql, *a)


def ex(sql, *a):
    return c.portal.call(pg.execute, sql, *a)


def pro_of(email):
    return q1("select p.id::text as id from pro_profiles p join users u on u.id = p.user_id "
              "where u.email = $1", email)["id"]


def widget(b, tag):
    """A contact-form widget on the business's own website."""
    site = f"plans-{tag}.test"
    # A confirmed address is needed to switch the widget on (migration 100).
    ex("update users set is_email_verified = true where id = $1::uuid", b.get("/api/auth/me").json()["id"])
    r = b.put("/api/calculator", json={"mode": "contact", "allowed_origins": [site],
                                       "privacy_url": f"https://{site}/ds", "enabled": True})
    assert r.status_code == 200, detail(r)
    SITES[tag] = (r.json()["public_key"], f"https://{site}")


def enquire(c, tag, name="Hanna Hold", submission=None):
    key, origin = SITES[tag]
    _ip[0] += 1
    body = {"submission_id": submission or str(uuid.uuid4()), "name": name,
            "email": f"{name.split()[0].lower()}@kunde.example", "zip": "1100",
            "message": "Bitte um Rückruf wegen Anstrich.", "consent": True, "website": ""}
    c.cookies.clear()
    return c.post(f"/api/site-open/{key}/contact", content=json.dumps(body),
                  headers={"Origin": origin, "Content-Type": "text/plain;charset=UTF-8",
                           "X-Forwarded-For": f"198.51.{_ip[0] // 250}.{_ip[0] % 250 + 1}"})


def refused(r, code, section=None, used=None):
    if r.status_code != 402:
        return False
    b = r.json()
    ok = b.get("code") == code and bool(b.get("detail")) and b.get("plan_page") == "/billing"
    if section:
        ok = ok and b.get("section") == section
    if used is not None:
        ok = ok and b.get("limit") == 10 and b.get("used") == used
    return ok


def held_count(pro_id):
    return q1("select count(*) as n from held_enquiries where pro_id = $1", pro_id)["n"]


with TestClient(entry.app) as c:
    print("\n── migration 098 and a new business ──")
    cols = {r["column_name"] for r in q(
        "select column_name from information_schema.columns where table_name = 'pro_profiles'")}
    check({"plan", "plan_status", "trial_ends_at", "plan_activated_at", "plan_activated_by",
           "plan_ended_at"} <= cols, "pro_profiles carries the plan columns")
    for t in ("plan_requests", "plan_events", "held_enquiries"):
        check(q1("select to_regclass($1) is not null as ok", t)["ok"], f"table {t}")

    a_mail = register(c, "alpha")
    b_mail = register(c, "beta")
    o_mail = register(c, "owner")
    adm_mail = register(c, "admin", onboard=False)
    ex("update users set role = 'admin' where email = $1", adm_mail)
    ex("update users set is_email_verified = true where email = $1", o_mail)
    A, B, O, ADM = (As(c, m) for m in (a_mail, b_mail, o_mail, adm_mail))
    a_pro, b_pro, o_pro = pro_of(a_mail), pro_of(b_mail), pro_of(o_mail)

    row = q1("select p.plan, p.plan_status, p.plan_tier, p.trial_ends_at - u.created_at as span "
             "from pro_profiles p join users u on u.id = p.user_id where p.id = $1", a_pro)
    check(row["plan"] == "explorer" and row["plan_status"] == "trial" and row["plan_tier"] == "explorer",
          f"a new business is on the explorer trial ({dict(row)})")
    check(abs(row["span"].total_seconds() - 30 * 86400) < 120, "the trial runs 30 days from sign-up")
    r = A.get("/api/plan")
    p = r.json()
    check(r.status_code == 200 and p["status"] == "trial" and p["days_left"] == 30
          and p["read_only"] is False and all(p["features"].values()),
          f"GET /api/plan: trial, 30 days, everything on ({detail(r)})")
    check(list(p["usage"]) == list(plans.SECTIONS)
          and all(u == {"used": 0, "limit": 10} for u in p["usage"].values()), "usage 0 of 10 everywhere")
    check(p["plan_name"] and p["held_enquiries"] == 0 and p["open_request"] is None, "name, nothing held")
    me = A.get("/api/auth/me").json()
    check((me.get("user") or me).get("plan_tier") == "explorer", "plan_tier follows the plan")

    cat = json.loads((ROOT / "data" / "owner_catalog.json").read_text(encoding="utf-8"))
    items = {i["key"]: i for g in cat["groups"] for i in g["items"]}
    r = A.get("/api/plan/catalog")
    got = {i["key"]: i for i in r.json()["plans"]}
    check(r.status_code == 200 and set(got) == set(plans.PLANS), "the catalogue lists the five plans")
    check(all(got[k]["name"] == items[k]["name"] and got[k]["price"] == items[k]["price"]
              and got[k]["term"] == items[k].get("term") for k in got),
          "names, prices and terms are the owner catalogue's")

    print("\n── trial: 10 per section, 402 at the 11th ──")
    BILLABLE = {"type": "private", "address": "Teststraße 1", "postal_code": "1010", "city": "Wien",
                "country": "AT", "force": True}
    for who in (A, B):
        assert who.patch("/api/profile/pro", json={"vat_id": "ATU12345678"}).status_code < 400
    cust = A.post("/api/customers", json={"name": "Kundin Alpha", **BILLABLE}).json()["customer"]
    jobs = []
    for i in range(10):
        r = A.post("/api/jobs", json={"title": f"Auftrag {i}", "customer_id": cust["id"]})
        jobs.append(r.json()["id"])
    r = A.post("/api/jobs", json={"title": "Auftrag 11", "customer_id": cust["id"]})
    check(refused(r, "plan_limit", "auftraege", 10), f"Aufträge: the 11th is 402 plan_limit ({detail(r)})")

    quotes = []
    for i in range(10):
        r = A.post("/api/quotes", json={"job_id": jobs[i], "lines": LINE})
        quotes.append(r.json()["id"])
    check(len(set(quotes)) == 10, "10 quotes")
    r = A.post("/api/quotes", json={"job_id": jobs[0], "lines": LINE})
    check(refused(r, "plan_limit", "angebote", 10), f"Angebote: the 11th is 402 ({detail(r)})")
    r = A.post(f"/api/quotes/{quotes[0]}/revise", json={"lines": LINE * 2})
    check(r.status_code == 201, f"a new version of an existing quote counts once: allowed ({r.status_code})")
    r = A.post(f"/api/quotes/{quotes[0]}/duplicate", json={})
    check(refused(r, "plan_limit", "angebote", 10), "a duplicate is a new quote: 402")

    invs = []
    for i in range(10):
        r = A.post("/api/invoices", json={"customer_id": cust["id"], "lines": LINE, **SERVICE})
        invs.append(r.json()["id"])
    r = A.post("/api/invoices", json={"customer_id": cust["id"], "lines": LINE, **SERVICE})
    check(refused(r, "plan_limit", "rechnungen", 10), f"Rechnungen: the 11th is 402 ({detail(r)})")
    r = A.post(f"/api/jobs/{jobs[1]}/draft-invoice", json={})
    check(refused(r, "plan_limit", "rechnungen", 10), "drawing an invoice from a job: 402 too")
    issued = A.post(f"/api/invoices/{invs[0]}/issue", json=SERVICE)
    check(issued.status_code < 400, f"issuing an existing draft at the limit ({issued.status_code} {detail(issued)})")
    r = A.post(f"/api/invoices/{invs[0]}/storno", json={"reason": "Falscher Betrag"})
    check(r.status_code == 201, f"Storno at the limit: allowed ({r.status_code} {detail(r)})")
    paid_on = A.post(f"/api/invoices/{invs[1]}/issue", json=SERVICE).json()
    r = A.post(f"/api/invoices/{invs[1]}/payments", json={"amount": 10, "method": "transfer"})
    check(r.status_code == 201, f"recording a payment at the limit: allowed ({r.status_code} {detail(r)})")
    r = A.post(f"/api/invoices/{invs[1]}/reminders", json={})
    check(r.status_code != 402, f"a reminder on an existing invoice is never refused ({r.status_code})")
    check(A.get("/api/plan").json()["usage"]["rechnungen"]["used"] == 10, "the Storno does not count")

    for i in range(10):
        A.post("/api/recurring", json={"customer_id": cust["id"], "title": f"Wartung {i}",
                                       "cadence": "monthly", "starts_on": "2027-01-04"})
    r = A.post("/api/recurring", json={"customer_id": cust["id"], "title": "Wartung 11",
                                       "cadence": "monthly", "starts_on": "2027-01-04"})
    check(refused(r, "plan_limit", "wartung", 10), f"Wartungsverträge: the 11th is 402 ({detail(r)})")

    for i in range(10):
        A.post("/api/tax/expenses", json={"vendor": f"Baumarkt {i}", "gross_amount": 12.0})
    r = A.post("/api/tax/expenses", json={"vendor": "Baumarkt 11", "gross_amount": 12.0})
    check(refused(r, "plan_limit", "ausgaben", 10), f"Ausgaben: the 11th is 402 ({detail(r)})")
    r = A.post("/api/tax/receipts", json={"vendor": "Beleg", "gross_amount": 3.0})
    check(refused(r, "plan_limit", "ausgaben", 10), "a receipt is an expense: 402")

    for i in range(10):
        A.put(f"/api/calc/drafts/d_p5_{i}", json={"kind": "estimate", "title": f"K {i}", "entry": {"net": i}})
    r = A.put("/api/calc/drafts/d_p5_10", json={"kind": "estimate", "title": "K 11", "entry": {}})
    check(refused(r, "plan_limit", "kalkulationen", 10), f"Kalkulationen: the 11th is 402 ({detail(r)})")
    r = A.put("/api/calc/drafts/d_p5_3", json={"kind": "estimate", "title": "K 3 neu", "entry": {"net": 7}})
    check(r.status_code == 200, f"saving an existing Kalkulation again: allowed ({r.status_code})")

    projects = []
    for i in range(10):
        projects.append(A.post("/api/jobs", json={"title": f"Projekt {i}", "mode": "project"}).json()["id"])
    r = A.post("/api/jobs", json={"title": "Projekt 11", "mode": "project"})
    check(refused(r, "plan_limit", "projekte", 10), f"Projekte: the 11th is 402 ({detail(r)})")
    r = A.patch(f"/api/jobs/{jobs[2]}", json={"mode": "project"})
    check(refused(r, "plan_limit", "projekte", 10), "turning a job into the 11th project: 402")

    r = A.post("/api/customers", json={"name": "Kunde Elf", "city": "Wien", "force": True})
    check(r.status_code == 201, "customers are never limited")
    usage = A.get("/api/plan").json()["usage"]
    check(all(usage[s]["used"] == 10 for s in plans.SECTIONS if s != "anfragen"),
          f"usage shows 10 of 10 ({ {k: v['used'] for k, v in usage.items()} })")

    print("\n── trial: the 11th website enquiry is held ──")
    widget(A, "alpha")
    refs = []
    for i in range(10):
        r = enquire(c, "alpha", name=f"Kunde{i} Web")
        refs.append(r.json().get("reference"))
    check(all(refs), "10 website enquiries accepted")
    sub = str(uuid.uuid4())
    r = enquire(c, "alpha", name="Hanna Hold", submission=sub)
    check(r.status_code == 200 and r.json()["ok"] is True
          and re.fullmatch(r"A-[A-Z0-9]{6}", r.json().get("reference") or ""),
          f"the 11th: the visitor sees the normal success with a reference ({detail(r)})")
    held_ref = r.json()["reference"]
    check(set(r.json()) == {"ok", "reference"}, "nothing about the plan in the visitor's answer")
    r2 = enquire(c, "alpha", name="Hanna Hold", submission=sub)
    check(r2.status_code == 200 and r2.json()["reference"] == held_ref, "sent again: the same enquiry")
    check(held_count(a_pro) == 1, "one held enquiry stored")
    hr = q1("select * from held_enquiries where pro_id = $1", a_pro)
    lead = json.loads(hr["lead"]) if isinstance(hr["lead"], str) else hr["lead"]
    check(hr["reason"] == "trial_limit" and hr["kind"] == "website_contact"
          and lead["contact"]["name"] == "Hanna Hold" and lead["payload"].get("consent"),
          "stored with the reason, the enquirer and the consent record")
    lst = A.get("/api/jobs/leads", params={"filter": "open", "limit": 200}).json()
    n_lead = q1("select count(*) as n from jobs where pro_id = $1 and status = 'lead' "
                "and deleted_at is null", a_pro)["n"]
    check(lst["total"] == n_lead and "Hanna" not in json.dumps(lst), "invisible in the Anfragen list")
    check(lst["counts"]["held"] == 1 and lst["counts"]["open"] == n_lead, "counted only as held")
    check("Hanna" not in A.get("/api/jobs", params={"q": "Hanna"}).text, "not in the job search")
    check("Hanna" not in A.get("/api/customers", params={"q": "Hanna"}).text, "no customer row for it")
    check(q1("select count(*) as n from customers where pro_id = $1 and name = 'Hanna Hold'", a_pro)["n"] == 0,
          "nothing written to customers")
    notes = A.get("/api/notifications").json()["notifications"]
    held_note = next((n for n in notes if n["kind"] == "web_inquiry_held"), None)
    check(held_note is not None and "Hanna" not in json.dumps(held_note)
          and "hanna@" not in json.dumps(held_note), "a notification without the enquirer's details")
    check(A.get("/api/plan").json()["held_enquiries"] == 1, "the plan page counts it")
    r = A.post("/api/jobs/from-lead", json={"title": "Anruf Herr Elf", "customer": {"name": "Herr Elf"}})
    check(refused(r, "plan_limit", "anfragen", 10), f"the 11th enquiry captured by hand: 402 ({detail(r)})")

    print("\n── B: isolation and plan requests ──")
    check(B.get("/api/plan").json()["held_enquiries"] == 0, "B sees none of A's held enquiries")
    check(B.get("/api/jobs/leads/counts").json()["held"] == 0, "and none in its counts")
    r = B.post("/api/plan/request", json={"plan": "team"})
    check(r.status_code == 201 and r.json()["plan"] == "team", f"Plan anfragen ({detail(r)})")
    r = B.post("/api/plan/request", json={"plan": "team_plus"})
    check(r.status_code == 201 and q1("select count(*) as n from plan_requests where pro_id = $1 "
                                      "and done_at is null", b_pro)["n"] == 1,
          "asking again updates the one open request")
    r = B.post("/api/plan/request", json={"plan": "explorer"})
    check(r.status_code == 422, "the trial cannot be requested")
    check(B.get("/api/plan").json()["open_request"]["plan"] == "team_plus", "B sees its request")
    check(A.get("/api/plan").json()["open_request"] is None, "A does not see B's request")
    adm_uid = q1("select id from users where email = $1", adm_mail)["id"]
    n = q1("select count(*) as n from notifications where user_id = $1 and kind = 'plan_request'", adm_uid)["n"]
    check(n >= 1, "the admins are told in the app")
    check(q1("select count(*) as n from plan_events where pro_id = $1 and action = 'request'", b_pro)["n"] == 2,
          "each request recorded")

    print("\n── admin routes: non-admins 403 ──")
    admin_calls = [("get", "/api/admin/plans", None), ("get", "/api/admin/plan-requests", None),
                   ("post", f"/api/admin/plans/{a_pro}/activate", {"plan": "team"}),
                   ("post", f"/api/admin/plans/{a_pro}/extend", {"days": 5}),
                   ("post", f"/api/admin/plans/{a_pro}/end", None),
                   ("get", f"/api/admin/plans/{a_pro}/events", None),
                   ("post", f"/api/admin/plan-requests/{uuid.uuid4()}/done", None)]
    for who, client in (("A", A), ("B", B)):
        codes = [getattr(client, m)(u, **({"json": j} if j is not None else {})).status_code
                 for m, u, j in admin_calls]
        check(all(s == 403 for s in codes), f"{who}: every admin plan route 403 ({codes})")
    check(A.get("/api/plan").json()["status"] == "trial", "and nothing changed")

    print("\n── admin: list, requests ──")
    r = ADM.get("/api/admin/plans", params={"q": "Betrieb alpha"})
    row = next((b for b in r.json()["businesses"] if b["pro_id"] == a_pro), None)
    check(r.status_code == 200 and row is not None and row["status"] == "trial"
          and row["held_enquiries"] == 1 and row["usage"]["angebote"]["used"] == 10,
          f"the admin sees plan, status, usage and held enquiries ({detail(r)})")
    reqs = ADM.get("/api/admin/plan-requests").json()["requests"]
    breq = next((x for x in reqs if x["pro_id"] == b_pro), None)
    check(breq is not None and breq["plan"] == "team_plus" and breq["plan_name"], "B's open request listed")
    r = ADM.post(f"/api/admin/plan-requests/{breq['id']}/done")
    check(r.status_code == 200 and B.get("/api/plan").json()["open_request"] is None, "marked done")
    check(ADM.post(f"/api/admin/plan-requests/{breq['id']}/done").status_code == 404, "done twice: 404")
    check(ADM.post(f"/api/admin/plans/{uuid.uuid4()}/activate", json={"plan": "solo"}).status_code == 404,
          "an unknown business: 404")
    check(ADM.post(f"/api/admin/plans/{a_pro}/activate", json={"plan": "explorer"}).status_code == 422,
          "the trial is not a plan to activate")

    print("\n── activation releases the held enquiries; Solo ──")
    r = ADM.post(f"/api/admin/plans/{a_pro}/activate", json={"plan": "solo"})
    check(r.status_code == 200 and r.json()["released"] == 1, f"Solo active, 1 released ({detail(r)})")
    check(held_count(a_pro) == 0, "nothing held any more")
    rel = q1("select j.*, j.lead_captured_at = $3 as same_time from jobs j where pro_id = $1 "
             "and lead_payload ->> 'reference' = $2", a_pro, held_ref, hr["received_at"])
    check(rel is not None and rel["status"] == "lead" and rel["same_time"],
          "released as a lead, with the time it came in")
    check(A.get("/api/jobs/leads/counts").json()["open"] == n_lead + 1, "now in the Anfragen")
    r = enquire(c, "alpha", name="Hanna Hold", submission=sub)
    check(r.json()["reference"] == held_ref, "the same submission still answers its reference")
    p = A.get("/api/plan").json()
    check(p["plan"] == "solo" and p["status"] == "active" and p["features"] == {
        "projects": False, "team": False, "widget": False}, "Solo: no projects, team or widget")
    check(all(u["limit"] is None for u in p["usage"].values()), "no limits on a paid plan")
    check([w["name"] for w in p["widget_plans"]] == [items["solo_plus"]["name"], items["team_plus"]["name"]],
          "the settings name the plans with the widget")
    check(A.post("/api/jobs", json={"title": "Auftrag 11", "customer_id": cust["id"]}).status_code == 201,
          "the 11th Auftrag now goes through")
    r = A.post("/api/jobs", json={"title": "Neues Projekt", "mode": "project"})
    check(refused(r, "plan_feature") and r.json()["feature"] == "projects"
          and r.json()["plans"] == ["team", "team_plus"], f"Solo: a new project 402 plan_feature ({detail(r)})")
    check(A.get(f"/api/jobs/{projects[0]}").status_code == 200, "an existing project stays readable")
    r = A.patch(f"/api/jobs/{projects[0]}", json={"title": "Umbenannt"})
    check(refused(r, "plan_feature"), f"editing it: 402 plan_feature ({r.status_code})")
    r = A.post(f"/api/jobs/{projects[0]}/diary", json={"text": "Heute gestrichen"})
    check(refused(r, "plan_feature"), "its site diary: 402 plan_feature")
    r = A.post(f"/api/jobs/{jobs[3]}/diary", json={"text": "Heute gestrichen"})
    check(r.status_code != 402, f"a simple job's diary is not a project ({r.status_code})")
    r = A.patch(f"/api/jobs/{jobs[3]}", json={"mode": "project"})
    check(refused(r, "plan_feature"), "turning a job into a project: 402 plan_feature")
    r = A.post("/api/pm/templates", json={"name": "Vorlage", "tasks": []})
    check(refused(r, "plan_feature"), "project templates: 402 plan_feature")
    r = enquire(c, "alpha", name="Wilma Widget")
    check(r.status_code == 200 and r.json()["ok"], "Solo: a widget enquiry still gets the success answer")
    hr2 = q1("select reason from held_enquiries where pro_id = $1", a_pro)
    check(hr2 is not None and hr2["reason"] == "no_widget", "and is held: the plan has no widget")
    check(q1("select count(*) as n from jobs where pro_id = $1 and deleted_at is null and mode = 'project'",
             a_pro)["n"] == 10, "the downgrade deleted no project")

    print("\n── Team, then Team Plus ──")
    ADM.post(f"/api/admin/plans/{a_pro}/activate", json={"plan": "team"})
    check(A.post("/api/jobs", json={"title": "Neues Projekt", "mode": "project"}).status_code == 201,
          "Team: projects again")
    check(A.patch(f"/api/jobs/{projects[0]}", json={"title": "Umbenannt"}).status_code == 200,
          "and editing them")
    check(held_count(a_pro) == 0, "activating Team released the held one too")
    enquire(c, "alpha", name="Theo Team")
    check(held_count(a_pro) == 1, "Team has no widget: held")
    r = ADM.post(f"/api/admin/plans/{a_pro}/activate", json={"plan": "team_plus"})
    check(r.json()["released"] == 1 and held_count(a_pro) == 0, "Team Plus releases it")
    before = q1("select count(*) as n from jobs where pro_id = $1 and lead_captured_at is not null", a_pro)["n"]
    enquire(c, "alpha", name="Paula Plus")
    after = q1("select count(*) as n from jobs where pro_id = $1 and lead_captured_at is not null", a_pro)["n"]
    check(after == before + 1 and held_count(a_pro) == 0, "Team Plus: the enquiry goes straight to Anfragen")
    ev = ADM.get(f"/api/admin/plans/{a_pro}/events").json()["events"]
    acts = [e["action"] for e in ev]
    check(acts.count("activate") == 3 and "release" in acts
          and all(e["actor_email"] == adm_mail for e in ev if e["action"] == "activate"),
          f"every activation recorded with who ({acts})")
    check(ADM.post(f"/api/admin/plans/{a_pro}/extend", json={"days": 7}).status_code == 409,
          "extending the trial of an active plan: 409")

    print("\n── B: trial ended, read-only ──")
    bcust = B.post("/api/customers", json={"name": "Kunde Beta", **BILLABLE}).json()["customer"]
    binv = B.post("/api/invoices", json={"customer_id": bcust["id"], "lines": LINE, **SERVICE}).json()
    B.post(f"/api/invoices/{binv['id']}/issue", json=SERVICE)
    binv2 = B.post("/api/invoices", json={"customer_id": bcust["id"], "lines": LINE, **SERVICE}).json()
    B.post(f"/api/invoices/{binv2['id']}/issue", json=SERVICE)
    widget(B, "beta")
    ex("update pro_profiles set trial_ends_at = now() - interval '1 day' where id = $1", b_pro)
    p = B.get("/api/plan").json()
    check(p["status"] == "ended" and p["read_only"] and p["days_left"] is None, "the plan reads ended")
    check(B.get("/api/jobs").status_code == 200 and B.get("/api/invoices").status_code == 200,
          "everything stays readable")
    r = B.get("/api/me/export")
    check(r.status_code == 200, f"the data export still works ({r.status_code})")
    r = B.post("/api/jobs", json={"title": "Neu"})
    check(refused(r, "plan_required"), f"creating: 402 plan_required ({detail(r)})")
    r = B.patch(f"/api/customers/{bcust['id']}", json={"city": "Graz"})
    check(r.status_code == 200, f"customers stay editable ({r.status_code})")
    r = B.post(f"/api/invoices/{binv['id']}/payments", json={"amount": 5, "method": "cash"})
    check(r.status_code == 201, f"recording a payment ({r.status_code} {detail(r)})")
    r = B.post(f"/api/invoices/{binv2['id']}/storno", json={"reason": "Doppelt"})
    check(r.status_code == 201, f"a Storno ({r.status_code} {detail(r)})")
    r = B.patch("/api/profile/pro", json={"vat_id": "ATU12345679"})
    check(r.status_code < 400, f"settings ({r.status_code} {detail(r)})")
    r = B.post("/api/plan/request", json={"plan": "solo"})
    check(r.status_code == 201, "Plan anfragen")
    r = enquire(c, "beta", name="Bruno Beta")
    check(r.status_code == 200 and r.json()["ok"] and r.json()["reference"], "a widget enquiry: success for the visitor")
    check(q1("select reason from held_enquiries where pro_id = $1", b_pro)["reason"] == "no_plan",
          "held: no plan")

    print("\n── the route walk: every mounted mutating tenant route ──")
    walked, wrong = 0, []
    for route in entry.app.routes:
        path = getattr(route, "path", "")
        if not path.startswith("/api/") or path.startswith(plans.NOT_TENANT_PREFIXES):
            continue
        for m in sorted(getattr(route, "methods", None) or ()):
            if m in plans.SAFE_METHODS:
                continue
            key = f"{m} {path}"
            if key in plans.NEVER_LIMITED:
                continue                     # allowlisted; the ones above were called
            url = re.sub(r"\{[^}]+\}", "00000000-0000-0000-0000-000000000000", path)
            r = getattr(B, m.lower())(url, json={}) if m != "DELETE" else B.delete(url)
            walked += 1
            if not refused(r, "plan_required"):
                wrong.append(f"{key} -> {r.status_code}")
    check(walked > 60 and not wrong, f"{walked} routes refused with 402 plan_required ({wrong[:8]})")
    allow = sorted(plans.NEVER_LIMITED)
    print(f"       allowlisted, not walked: {len(allow)}")

    print("\n── the held-enquiry purge ──")
    gamma = register(c, "gamma")
    G = As(c, gamma)
    g_pro = pro_of(gamma)
    widget(G, "gamma")
    ex("update pro_profiles set trial_ends_at = now() - interval '10 days' where id = $1", g_pro)
    enquire(c, "gamma", name="Greta Gamma")
    check(held_count(g_pro) == 1, "Gamma (ended 10 days ago) holds one")
    n_cust_b = q1("select count(*) as n from customers where pro_id = $1", b_pro)["n"]
    hdr = {"Authorization": f"Bearer {os.environ['PURGE_SECRET']}"}
    c.cookies.clear()
    r = c.post("/api/me/purge-due", headers=hdr)
    check(r.status_code == 200 and r.json().get("held_enquiries_deleted") == 0,
          f"nothing due yet ({detail(r)})")
    check(held_count(b_pro) == 1, "B's held enquiry is kept within 30 days")
    ex("update pro_profiles set trial_ends_at = now() - interval '31 days' where id = $1", b_pro)
    r = c.post("/api/me/purge-due", headers=hdr)
    check(r.status_code == 200 and r.json().get("held_enquiries_deleted") == 1,
          f"30 days after the trial ended without a plan: deleted, counted ({detail(r)})")
    check(held_count(b_pro) == 0 and held_count(g_pro) == 1, "B's gone, Gamma's kept")
    check(q1("select count(*) as n from customers where pro_id = $1", b_pro)["n"] == n_cust_b,
          "no customer row touched")

    print("\n── admin: extend and end ──")
    r = ADM.post(f"/api/admin/plans/{b_pro}/extend", json={"days": 14})
    p = B.get("/api/plan").json()
    check(r.status_code == 200 and p["status"] == "trial" and p["days_left"] == 14,
          f"an ended trial extended by 14 days from today ({detail(r)})")
    check(B.post("/api/jobs", json={"title": "Wieder offen"}).status_code == 201, "B can create again")
    check(ADM.post(f"/api/admin/plans/{b_pro}/extend", json={"days": 0}).status_code == 422, "0 days: 422")
    r = ADM.post(f"/api/admin/plans/{a_pro}/end")
    check(r.status_code == 200 and A.get("/api/plan").json()["read_only"], "ending A's plan: read-only")
    check(refused(A.post("/api/jobs", json={"title": "x"}), "plan_required"), "A: 402 plan_required")
    check(q1("select count(*) as n from jobs where pro_id = $1 and deleted_at is null", a_pro)["n"] > 30,
          "ending the plan deleted nothing")
    ev = {e["action"]: e for e in ADM.get(f"/api/admin/plans/{b_pro}/events").json()["events"]}
    check(ev.get("extend", {}).get("actor_email") == adm_mail
          and ev["extend"]["detail"]["days"] == 14, "the extension recorded: who, when, what")
    r = ADM.post(f"/api/admin/plans/{a_pro}/activate", json={"plan": "team_plus"})
    check(r.status_code == 200 and A.post("/api/jobs", json={"title": "Wieder aktiv"}).status_code == 201,
          "re-activated after the end")

    print("\n── admins are never limited ──")
    ex("update pro_profiles set trial_ends_at = now() - interval '60 days' where id = $1", o_pro)
    p = O.get("/api/plan").json()
    check(p["unlimited"] and not p["read_only"], f"the owner's business: unlimited ({p['status']})")
    for i in range(11):
        r = O.post("/api/jobs", json={"title": f"Owner {i}"})
    check(r.status_code == 201, "an ended trial and 11 Aufträge: still creating")
    widget(O, "owner")
    enquire(c, "owner", name="Olga Owner")
    check(held_count(o_pro) == 0, "and enquiries are never held")
    ex("update users set is_email_verified = false where email = $1", o_mail)
    check(refused(O.post("/api/jobs", json={"title": "z"}), "plan_required"),
          "the same address unverified is not an admin")

print("\nALL PASS" if not fails else f"\n{len(fails)} FAILED:\n  " + "\n  ".join(fails))
sys.exit(1 if fails else 0)
